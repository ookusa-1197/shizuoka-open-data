# -*- coding: utf-8 -*-
"""
静岡県教育委員会「高等学校等卒業者の卒業後の状況調査」の PDF から、次の2つを表に整える。

  ・市町別進路別卒業者数（当年度卒、全日制・定時制）：高校の所在地の市町ごとの、卒業者・大学等進学者・専修学校等・
    公共職業能力開発施設等・就職者等・それ以外。地域（伊豆半島・東部・中部・志太榛原・中東遠・西部）の小計も含む。
  ・所在地別大学・短大進学者数（当年度卒）：県内（静岡県）・東京都・その他の別。県外の大学へ進んだ人の割合を出せる。

PDF の形：
  ・表の番号は年によって違う（2019～2020年は表4・表10、2021年以降は表3・表9）ので、表の題名で探す。
  ・数字の中に空白が入ることがある（「5 ,756」）ので、空白を消して読む。
  ・就職者の列の分け方が年で違う（2019～2020年：正規・非正規と「一時的な仕事に就いた者」、
    2021年以降：自営業主等・常用労働者（無期・有期）・臨時労働者）。どちらも合計して「就職者等」にそろえる。

出力（data/processed/）：
  shizuoka_sotsugo_shichou.csv … 卒業年（3月）・地域/市町・種別・卒業者・大学等進学者・専修学校等・公共職業能力開発施設等・就職者等・その他・大学等進学率・就職率
  shizuoka_sotsugo_shozaichi.csv … 卒業年・県内・東京都・その他・計・県外の割合（大学・短大進学者）
  shizuoka_sotsugo_check.csv … 検算（市町の合計＝地域の小計、地域の合計＝県計、各行の進路の合計＝卒業者）

出典：静岡県教育委員会「高等学校等卒業者の卒業後の状況調査」
"""
import re
from pathlib import Path

import pandas as pd
import pdfplumber

RAW = Path("data/raw/shizuoka_sotsugo")
OUT = Path("data/processed")
REGIONS = ["伊豆半島", "東部", "中部", "志太榛原・中東遠", "西部"]


def num(c):
    s = re.sub(r"\s", "", str(c or ""))
    if s in ("", "－", "-", "―", "None"):
        return 0
    return int(s.replace(",", ""))


def clean(c):
    return re.sub(r"\s", "", str(c or ""))


def shichou(pdf, year):
    for page in pdf.pages:
        if "市町別進路別卒業者数" not in (page.extract_text() or ""):
            continue
        for t in page.extract_tables():
            head = [clean(c) for c in t[0]]
            if not head or head[0] != "市町":
                continue
            # 列の位置：就職の列は「Ｅ」から「左記以外の者」の手前まで（古い形式の「Ｆ一時的な仕事」も含める）
            i_e = next(i for i, h in enumerate(head) if h.startswith("Ｅ"))
            i_other = next(i for i, h in enumerate(head) if h.startswith("左記以外"))
            i_unk = next(i for i, h in enumerate(head) if h.startswith("不詳"))
            rows = []
            for r in t[1:]:
                name = clean(r[0])
                if not name or name in ("市町",) or not re.search(r"[市町村部島遠計]$", name):
                    continue
                v = [0] + [num(c) for c in r[1:]]
                rows.append({
                    "卒業年": year, "地域・市町": name,
                    "種別": "県計" if name in ("計", "合計", "県計") else ("地域" if name in REGIONS else "市町"),
                    "卒業者": v[1], "大学等進学者": v[2], "専修学校等": v[3], "公共職業能力開発施設等": v[4],
                    "就職者等": sum(v[i_e:i_other]), "その他": v[i_other], "不詳・死亡": v[i_unk],
                })
            return rows
    raise SystemExit(f"{year}年：市町別進路別卒業者数の表が見つかりませんでした")


def shozaichi(pdf, year):
    for page in pdf.pages:
        text = page.extract_text() or ""
        if "所在地別大学" not in text:
            continue
        ls = text.split("\n")
        k = next(i for i, l in enumerate(ls) if "所在地別大学" in l)
        nums = []
        for l in ls[k:k + 20]:
            if l.startswith("人数"):
                nums.append(int(l.split()[-1].replace(",", "")))  # いちばん右＝大学・短大の計（男女計）
        if len(nums) >= 4:
            return {"卒業年": year, "県内": nums[0], "東京都": nums[1], "その他": nums[2], "計": nums[3]}
    raise SystemExit(f"{year}年：所在地別大学・短大進学者数の表が見つかりませんでした")


def main():
    rows, places, checks = [], [], []
    for p in sorted(RAW.glob("sotsugo_*.pdf")):
        year = int(re.search(r"(\d{4})", p.stem).group(1))
        with pdfplumber.open(p) as pdf:
            r = shichou(pdf, year)
            s = shozaichi(pdf, year)
        rows += r
        places.append(s)
        d = pd.DataFrame(r)
        cols = ["大学等進学者", "専修学校等", "公共職業能力開発施設等", "就職者等", "その他", "不詳・死亡"]
        # 県計の行で PDF の文字が重なり、就職者の一部のマスが読めない年がある（2020年）。そのときは差し引きで補い、地域の合計と照らす
        for i in d.index[d["種別"] == "県計"]:
            rest = d.loc[i, cols].sum()
            if rest != d.loc[i, "卒業者"]:
                fill = d.loc[i, "卒業者"] - (rest - d.loc[i, "就職者等"])
                reg_sum = d.loc[d["種別"] == "地域", "就職者等"].sum()
                checks.append({"卒業年": year, "検算": "県計の就職者等を差し引きで補った（PDF の読み取りの欠け）", "対象": int(fill),
                               "不一致": int(fill != reg_sum), "不一致の行": f"地域の合計 {int(reg_sum)}"})
                r[i]["就職者等"] = int(fill)
                d.loc[i, "就職者等"] = int(fill)
        # 各行：進路の合計＝卒業者
        bad = d[d[cols].sum(axis=1) != d["卒業者"]]
        checks.append({"卒業年": year, "検算": "各行の進路の合計＝卒業者", "対象": len(d), "不一致": len(bad),
                       "不一致の行": "、".join(bad["地域・市町"])})
        # 市町の合計＝地域の小計（表の並び順：地域の行の下にその市町が並ぶ）
        cur, sums = None, {}
        for _, x in d.iterrows():
            if x["種別"] == "地域":
                cur = x["地域・市町"]
                sums[cur] = 0
            elif x["種別"] == "市町" and cur:
                sums[cur] += x["卒業者"]
        reg = d[d["種別"] == "地域"].set_index("地域・市町")["卒業者"]
        for k, v in reg.items():
            checks.append({"卒業年": year, "検算": f"市町の合計＝{k}", "対象": int(v), "不一致": int(v != sums.get(k)),
                           "不一致の行": "" if v == sums.get(k) else f"市町の合計 {sums.get(k)}"})
        tot = d[d["種別"] == "県計"]["卒業者"]
        if len(tot):
            checks.append({"卒業年": year, "検算": "地域の合計＝県計", "対象": int(tot.iloc[0]), "不一致": int(tot.iloc[0] != reg.sum()),
                           "不一致の行": "" if tot.iloc[0] == reg.sum() else f"地域の合計 {reg.sum()}"})
        checks.append({"卒業年": year, "検算": "所在地別：県内＋東京都＋その他＝計", "対象": s["計"],
                       "不一致": int(s["県内"] + s["東京都"] + s["その他"] != s["計"]), "不一致の行": ""})
    df = pd.DataFrame(rows)
    df["大学等進学率（%）"] = (df["大学等進学者"] / df["卒業者"] * 100).round(1)
    df["就職率（%）"] = (df["就職者等"] / df["卒業者"] * 100).round(1)
    pl = pd.DataFrame(places)
    pl["県外の割合（%）"] = ((pl["東京都"] + pl["その他"]) / pl["計"] * 100).round(1)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "shizuoka_sotsugo_shichou.csv", index=False, encoding="utf-8-sig")
    pl.to_csv(OUT / "shizuoka_sotsugo_shozaichi.csv", index=False, encoding="utf-8-sig")
    ck = pd.DataFrame(checks)
    ck.to_csv(OUT / "shizuoka_sotsugo_check.csv", index=False, encoding="utf-8-sig")
    print(f"市町別：{len(df)} 行（{df['卒業年'].min()}～{df['卒業年'].max()}年3月卒、市町 {df[df['種別']=='市町']['地域・市町'].nunique()}）")
    print("検算で不一致のあった項目:", int((ck["不一致"] > 0).sum()), "/", len(ck))
    print(ck[ck["不一致"] > 0].to_string())
    print(pl.to_string(index=False))
    print(df[df["地域・市町"].isin(["静岡市", "県計", "計"])][["卒業年", "地域・市町", "卒業者", "大学等進学者", "専修学校等", "就職者等", "大学等進学率（%）", "就職率（%）"]].to_string(index=False))


if __name__ == "__main__":
    main()

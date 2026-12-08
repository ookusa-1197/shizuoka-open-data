# -*- coding: utf-8 -*-
"""
data/raw/shizuoka_city/ の Excel を、分析に使える CSV に整える。

出力（data/processed/）:
  shizuoka_machi_5sai.csv     町名別・5歳階級別人口（時点×町×性別、年齢階級は列）
  shizuoka_machi_15-19.csv    町名別の15～19歳人口と総人口（時点×町、総数のみ）
  shizuoka_ku_1sai.csv        区別・1歳階級別人口（時点×区×区分×性別×年齢）
  population_18sai.csv        市町別の18歳人口（各年9月末）
  shizuoka_population_check.csv  検算結果（町の合計＝市の合計、町名別＝区別）

秘匿について:
  町名別ファイルでは、人数の少ない町を「×」で伏せ、その人数を同じ「秘（番号）」の町に合算している。
  伏せられた町は人口を空欄にし、「秘匿グループ」列に番号を残す。合算先の町の人数はそのまま使う。
  このため、町の合計は市の合計と一致する。
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/shizuoka_city")
OUT = Path("data/processed")


def sheet_sex(sheet):
    """シート名から性別を判定する。名前の付け方は年によって違う（例「総数（男）open」「男性 open」）。"""
    s = str(sheet)
    if "男" in s:
        return "男"
    if "女" in s:
        return "女"
    if "総数" in s:
        return "総数"
    return None


def clean_name(s):
    s = str(s)
    m = re.search(r"※秘\s*([0-9０-９]+)", s)
    grp = None
    if m:
        grp = int(m.group(1).translate(str.maketrans("０１２３４５６７８９", "0123456789")))
    name = re.sub(r"※秘\s*[0-9０-９]+", "", s).replace("　", "").strip()
    return name, grp


def judge(a, b):
    """一致／元データの差（差が10人以内かつ0.5%以内）／不一致"""
    if a == b:
        return "一致"
    if abs(a - b) <= 10 and abs(a - b) <= max(a, b) * 0.005:
        return "元データの差"
    return "不一致"


def read_machi(path, point):
    frames = []
    for sheet, df in pd.read_excel(path, sheet_name=None, header=None).items():
        sex = sheet_sex(sheet)
        if sex is None:
            continue
        hdr_row = df.index[df[0].astype(str).str.strip() == "町コード"][0]
        cols = [str(c).strip() for c in df.iloc[hdr_row]]
        body = df.iloc[hdr_row + 1:].copy()
        body.columns = cols
        body = body[pd.to_numeric(body["町コード"], errors="coerce").notna()]
        body["町コード"] = body["町コード"].astype(int)
        body = body[body["町コード"] != 0]  # 0 は静岡市の合計行
        names = body["町名"].map(clean_name)
        body["町名"] = [n for n, _ in names]
        body["秘匿グループ"] = [g for _, g in names]
        body["区"] = body["区"].astype(str).str.replace("　", "").str.strip()
        age_cols = [c for c in cols if c.endswith("歳") or c.endswith("歳以上")]
        num_cols = ["総数"] + age_cols + (["世帯数"] if "世帯数" in cols else [])
        for c in num_cols:
            body[c] = pd.to_numeric(body[c].replace({"×": None, "x": None, "X": None}), errors="coerce")
        body["秘匿で空欄"] = body["総数"].isna()
        body.insert(0, "性別", sex)
        body.insert(0, "時点", point)
        keep = ["時点", "性別", "町コード", "区", "町名", "秘匿グループ", "秘匿で空欄", "総数"] + age_cols
        if sex == "総数" and "世帯数" in body:
            keep.append("世帯数")
        frames.append(body[keep])
        # 市の合計行（検算用）
        total = df.iloc[hdr_row + 1:]
        total = total[pd.to_numeric(total[0], errors="coerce") == 0]
        if len(total):
            t = total.iloc[0]
            frames[-1].attrs["city_total"] = {c: t[cols.index(c)] for c in ["総数"] + age_cols}
    return frames


def read_ku(path, point):
    rows = []
    for sheet, df in pd.read_excel(path, sheet_name=None, header=None).items():
        kubun = sheet.replace("（日本人・外国人）", "").strip() or sheet
        # 1行目に「市全体」「葵　区」…、2行目に「総数」「男」「女」が並ぶ
        r_area = next(i for i in range(6) if any(str(v).strip() == "市全体" for v in df.iloc[i]))
        r_sex = r_area + 1
        areas = [(j, str(v).replace("　", "").strip()) for j, v in enumerate(df.iloc[r_area]) if pd.notna(v)]
        for i in range(r_sex + 1, len(df)):
            age = str(df.iat[i, 0]).strip()
            if age in ("nan", ""):
                continue
            for j, area in areas:
                for k in range(3):
                    sex = str(df.iat[r_sex, j + k]).strip()
                    val = pd.to_numeric(df.iat[i, j + k], errors="coerce")
                    if sex in ("総数", "男", "女") and pd.notna(val):
                        rows.append({"時点": point, "区分": kubun, "区": area, "性別": sex, "年齢": age, "人口": int(val)})
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    machi, ku, checks = [], [], []
    for name, meta in sorted(manifest["files"].items()):
        path, point = RAW / name, meta["point"]
        if name.startswith("machi_5sai_"):
            for f in read_machi(path, point):
                machi.append(f)
                ct = f.attrs.get("city_total")
                if ct:
                    sex = f["性別"].iat[0]
                    for c, v in ct.items():
                        s = f[c].sum()
                        checks.append({"時点": point, "検算": f"町の合計＝市の合計（{sex}・{c}）", "町の合計": int(s), "市の合計": int(v), "判定": judge(int(s), int(v))})
        elif name.startswith("ku_1sai_"):
            ku.extend(read_ku(path, point))

    m = pd.concat(machi, ignore_index=True)
    m.to_csv(OUT / "shizuoka_machi_5sai.csv", index=False, encoding="utf-8-sig")
    m[m["性別"] == "総数"][["時点", "町コード", "区", "町名", "秘匿グループ", "秘匿で空欄", "15～19歳", "総数"]] \
        .to_csv(OUT / "shizuoka_machi_15-19.csv", index=False, encoding="utf-8-sig")
    k = pd.DataFrame(ku)
    k.to_csv(OUT / "shizuoka_ku_1sai.csv", index=False, encoding="utf-8-sig")
    # 18歳人口（市全体・各年9月末）。他の市町を足すときも同じ形（市町・年・18歳人口）で追記する
    a18 = k[(k["区分"] == "総数") & (k["区"] == "市全体") & (k["性別"] == "総数") & (k["年齢"] == "18歳") & k["時点"].str.endswith("-09")]
    pd.DataFrame({"市町": "静岡市", "年": a18["時点"].str[:4].astype(int), "18歳人口": a18["人口"].astype(int)}) \
        .to_csv(OUT / "population_18sai.csv", index=False, encoding="utf-8-sig")

    # 町名別（5歳）と区別（1歳）の突き合わせ：市全体・総数の15～19歳
    for p in sorted(k["時点"].unique()):
        a = k[(k["時点"] == p) & (k["区分"] == "総数") & (k["区"] == "市全体") & (k["性別"] == "総数")]
        ages = pd.to_numeric(a["年齢"].str.replace("歳", "", regex=False), errors="coerce")
        s1519 = int(a[ages.between(15, 19)]["人口"].sum())
        mm = m[(m["時点"] == p) & (m["性別"] == "総数")]["15～19歳"].sum()
        checks.append({"時点": p, "検算": "町名別の15～19歳＝区別（1歳）の15～19歳", "町の合計": int(mm), "市の合計": s1519, "判定": judge(int(mm), s1519)})

    c = pd.DataFrame(checks)
    c.to_csv(OUT / "shizuoka_population_check.csv", index=False, encoding="utf-8-sig")
    ng = c[c["判定"] == "不一致"]
    small = c[c["判定"] == "元データの差"]
    print(f"町名別 {len(m)} 行、区別 {len(k)} 行、検算 {len(c)} 項目（一致 {(c['判定'] == '一致').sum()}、元データの差 {len(small)}、不一致 {len(ng)}）")
    if len(small):
        print("元データの差（処理は続行）:")
        print(small.to_string(index=False))
    if len(ng):
        print(ng.head(20).to_string(), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

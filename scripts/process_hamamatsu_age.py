# -*- coding: utf-8 -*-
"""
浜松市「町字別・年齢別人口表」（区ごとの Excel、10月1日現在）を、町字ごとの表に整える。

元の Excel の形：
  ・区ごとのファイルに、地区ごとのシートがある（最初のシートは「利用上の注意」、次は区全体）。
  ・地区のシートには「町字別・年齢別人口表」の表が縦に並ぶ。1つ目は地区全体、2つ目からは町字。
  ・各表は 0～104歳以上の1歳ごとの人口（総数・男・女）と「計」。
  ・人数が少ない町字は秘匿され、数字が「x」で、近くの町字に合算されている。
    秘匿した町字の名前には「＊番号」、合算先の町字には「＠番号」が付く。

出力（data/processed/）：
  hamamatsu_machi_age.csv   … 時点・区（その時点の区）・現在の区・地区・町名・秘匿グループ・秘匿で空欄・13～19歳の各歳・15～19歳・総数
  hamamatsu_machi_15-19.csv … 入校分析アプリ用（静岡市の shizuoka_machi_15-19.csv と同じ列の形。区は現在の区）
  hamamatsu_age_check.csv   … 検算（町字の合計＝地区、地区の合計＝区、区の合計＝市）

2024年1月の区の再編（7区→3区）をまたいで比べられるよう、町名から「現在の区」を付ける（2024年以降の表から作る）。

出典：浜松市「町字別・年齢別人口表」
"""
import re
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/hamamatsu_city_age")
OUT = Path("data/processed")
AGES = list(range(13, 20))  # 入校分析で使う年齢（将来の見込みに13～17歳、入校率に15～19歳・18歳）
TITLE = "町字別"


def clean_name(label):
    """「(東　田　町）*1」→ ("東田町", "*", 1)"""
    t = re.sub(r"\s", "", str(label))
    m = re.search(r"([@＠*＊])(\d+)$", t)
    mark, num = (None, None)
    if m:
        mark, num = ("*" if m.group(1) in "*＊" else "@"), int(m.group(2))
        t = t[: m.start()]
    t = re.split(r"[(（]", t)[-1].strip("()（）")  # 「令和３年10月１日現在(新都田二丁目」のように日付と同じ欄のことがある
    t = re.sub(r"^(中央|浜名|浜北|天竜|中|東|西|南|北)区(?=.)", "", t)  # 「中区法枝町」→「法枝町」（区の境で分かれた町）
    return t, mark, num


def key(name):
    """表記ゆれを吸収した照合用の名前（ヶ・ケ、薗・園）"""
    return str(name).replace("ヶ", "ケ").replace("ヵ", "ケ").replace("薗", "園")


def to_num(v):
    s = str(v).strip().replace(",", "")
    if s in ("x", "X", "ｘ", "Ｘ"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def read_block(s, i):
    """表の始まりの行 i から、各歳の人口（総数）と計を読む"""
    ages, total = {}, None
    for r in range(i + 2, min(i + 45, len(s))):
        for c in (0, 4, 8):
            lab = str(s.iat[r, c]).strip()
            v = to_num(s.iat[r, c + 1])
            if re.fullmatch(r"\d+", lab):
                ages[int(lab)] = v
            elif lab.endswith("以上") and re.match(r"\d+", lab):
                ages[int(re.match(r"\d+", lab).group())] = v
            elif lab == "計":
                total = v
    return ages, total


def blocks(path, sheet):
    s = pd.read_excel(path, sheet_name=sheet, header=None, dtype=str)
    if s.shape[1] < 10:
        return []
    out = []
    for i in range(len(s)):
        if TITLE in str(s.iat[i, 1]):
            cells = [str(v) for v in s.iloc[i].tolist() if isinstance(v, str)]
            label = next((c for c in reversed(cells) if "(" in c or "（" in c), "")
            ages, total = read_block(s, i)
            out.append((label, ages, total))
    return out


def main():
    rows, checks = [], []
    files = sorted(p for p in RAW.glob("*-10-01_*.xls*"))
    for p in files:
        date, ward = p.stem.split("_", 1)
        jiten = date[:7]
        sheets = pd.ExcelFile(p).sheet_names
        if ward == "浜松市":
            for sh in sheets:
                bl = blocks(p, sh)
                if bl:
                    ages, total = bl[0][1], bl[0][2]
                    checks.append({"時点": jiten, "範囲": "浜松市（市の表）", "総数": total,
                                   "15～19歳": sum(ages.get(a) or 0 for a in range(15, 20))})
                    break
            continue
        ward_total = None
        for sh in sheets:
            if sh != ward and not sh.endswith("地区"):  # 「利用上の注意」や作業用のシートは読まない
                continue
            bl = blocks(p, sh)
            if not bl:
                continue
            if sh == ward:  # 区全体のシート
                ward_total = bl[0]
                continue
            district = sh
            # 1つ目の表は地区全体（名前が「浜松市」などと誤って付いている年もある）。
            # ただし地区全体の表がない年もあるので、残りの町字の合計と一致するときだけ地区全体とみなす。
            rest = sum(t or 0 for _, _, t in bl[1:])
            if bl[0][2] is not None and bl[0][2] == rest:
                d_ages, d_total, towns, note = bl[0][1], bl[0][2], bl[1:], ""
            else:
                towns, note = bl, "地区全体の表なし（町字の合計を使う）"
                d_total = sum(t or 0 for _, _, t in towns)
                d_ages = {a: sum((g.get(a) or 0) for _, g, _ in towns) for a in range(15, 20)}
            sum_tot, sum_1519 = 0, 0
            for label, ages, total in towns:
                name, mark, num = clean_name(label)
                hidden = total is None
                row = {"時点": jiten, "区": ward, "地区": district, "町名": name,
                       "秘匿グループ": num, "秘匿で空欄": hidden}
                for a in AGES:
                    row[f"{a}歳"] = ages.get(a)
                row["15～19歳"] = None if hidden else sum(ages.get(a) or 0 for a in range(15, 20))
                row["総数"] = total
                rows.append(row)
                sum_tot += total or 0
                sum_1519 += row["15～19歳"] or 0
            checks.append({"時点": jiten, "範囲": f"{ward} {district}", "総数": d_total, "町字の合計": sum_tot,
                           "15～19歳": sum(d_ages.get(a) or 0 for a in range(15, 20)), "町字の合計（15～19歳）": sum_1519,
                           "備考": note})
        if ward_total is not None:
            checks.append({"時点": jiten, "範囲": f"{ward}（区の表）", "総数": ward_total[2],
                           "15～19歳": sum(ward_total[1].get(a) or 0 for a in range(15, 20))})

    df = pd.DataFrame(rows)
    # 現在の区：2024年以降の表で町名ごとに決める（いちばん新しい時点の区）
    df["_k"] = df["町名"].map(key)
    latest = df.sort_values("時点").drop_duplicates("_k", keep="last").set_index("_k")
    new = df[df["時点"] >= "2024"].sort_values("時点").drop_duplicates("_k", keep="last").set_index("_k")["区"]
    df.insert(2, "現在の区", df["_k"].map(new))
    # 町名は最新の表記にそろえる（年をまたいで同じ町として続けるため）。元の表記も残す
    df.insert(5, "元の表記", df["町名"])
    df["町名"] = df["_k"].map(latest["町名"])
    df = df.drop(columns="_k")
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "hamamatsu_machi_age.csv", index=False, encoding="utf-8-sig")

    # 秘匿グループの番号は地区ごとに振られているので、区（現在の区）の中で重ならないよう地区名を付ける
    grp = df["地区"] + ":" + df["秘匿グループ"].astype("Int64").astype(str)
    app = df.assign(町コード="", 区=df["現在の区"].fillna(df["区"]), 秘匿グループ=grp.where(df["秘匿グループ"].notna()))[
        ["時点", "町コード", "区", "町名", "秘匿グループ", "秘匿で空欄", "15～19歳", "総数", "18歳"]]
    app.to_csv(OUT / "hamamatsu_machi_15-19.csv", index=False, encoding="utf-8-sig")

    # 検算：地区＝町字の合計、区＝地区の合計、市＝区の合計
    ck = pd.DataFrame(checks)
    res = []
    for _, r in ck.iterrows():
        if "町字の合計" in r and pd.notna(r.get("町字の合計")):
            ok = r["総数"] == r["町字の合計"] and r["15～19歳"] == r["町字の合計（15～19歳）"]
            res.append({**r.to_dict(), "検算": "一致" if ok else "不一致"})
    dist = ck[ck["町字の合計"].notna()] if "町字の合計" in ck else ck.iloc[0:0]
    for _, r in ck[ck["範囲"].str.endswith("（区の表）")].iterrows():
        ward = r["範囲"].replace("（区の表）", "")
        d = dist[(dist["時点"] == r["時点"]) & dist["範囲"].str.startswith(ward + " ")]
        ok = r["総数"] == d["総数"].sum() and r["15～19歳"] == d["15～19歳"].sum()
        res.append({**r.to_dict(), "地区の合計": d["総数"].sum(), "地区の合計（15～19歳）": d["15～19歳"].sum(),
                    "検算": "一致" if ok else "不一致"})
    wards = ck[ck["範囲"].str.endswith("（区の表）")]
    for _, r in ck[ck["範囲"] == "浜松市（市の表）"].iterrows():
        w = wards[wards["時点"] == r["時点"]]
        ok = r["総数"] == w["総数"].sum() and r["15～19歳"] == w["15～19歳"].sum()
        res.append({**r.to_dict(), "区の合計": w["総数"].sum(), "区の合計（15～19歳）": w["15～19歳"].sum(),
                    "検算": "一致" if ok else "不一致"})
    out = pd.DataFrame(res)
    out.to_csv(OUT / "hamamatsu_age_check.csv", index=False, encoding="utf-8-sig")
    print(f"町字の行 {len(df):,}（{df['時点'].min()}～{df['時点'].max()}、各時点の町字数 {df.groupby('時点').size().min()}～{df.groupby('時点').size().max()}）")
    print("現在の区が付かない町名:", sorted(set(df.loc[df["現在の区"].isna(), "町名"]))[:20])
    print("検算:", out["検算"].value_counts().to_dict())
    bad = out[out["検算"] != "一致"]
    if len(bad):
        print(bad.to_string())


if __name__ == "__main__":
    main()

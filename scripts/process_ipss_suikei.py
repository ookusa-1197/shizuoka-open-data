# -*- coding: utf-8 -*-
"""
社人研「日本の地域別将来推計人口（令和5(2023)年推計）」の静岡県のファイルを、市区町村×年×年齢階級の表に整える。

元の Excel の形：
  ・シートが市区町村ごと（「22100_静岡市」など、自治体コード_名前）。最初のシートは県全体。
  ・各シートの左の表が男女計：1列目が年齢階級（総数、0～4歳 … 95歳～、再掲）、2列目からが 2020年～2050年（5年おき）。
  ・2020年は国勢調査の実績値。政令市は市全体と区ごとの両方がある（浜松市の区は2024年の再編前の7区）。

出力（data/processed/）：
  ipss_suikei_shizuoka.csv … コード・市区町村・種別（県／市町／区）・親の市・年・年齢階級・人口（男女計、再掲は含めない）
  ipss_suikei_check.csv    … 検算（各歳階級の合計＝総数、市町の合計＝県、区の合計＝市）

出典：国立社会保障・人口問題研究所「日本の地域別将来推計人口（令和5(2023)年推計）」
"""
import re
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/ipss_suikei")
OUT = Path("data/processed")


def read_sheet(path, sheet):
    s = pd.read_excel(path, sheet_name=sheet, header=None)
    code, name = str(sheet).split("_", 1)
    head = next(i for i in range(10) if str(s.iat[i, 0]).strip() == "男女計")
    years = []
    for j in range(1, s.shape[1]):
        m = re.fullmatch(r"(\d{4})年", str(s.iat[head, j]).strip())
        if not m:
            break
        years.append((j, int(m.group(1))))
    rows, total = [], {}
    for i in range(head + 1, len(s)):
        lab = str(s.iat[i, 0]).strip()
        if lab in ("", "nan") or "再掲" in lab:
            continue
        if lab != "総数" and not re.fullmatch(r"\d+～\d+歳|\d+歳～", lab):  # 割合・指数の行は読まない
            continue
        for j, y in years:
            v = pd.to_numeric(s.iat[i, j], errors="coerce")
            if lab == "総数":
                total[y] = v
            else:
                rows.append({"コード": code, "市区町村": name, "年": y, "年齢階級": lab, "人口": v})
    return rows, total


def main():
    path = next(RAW.glob("suikei2023_shizuoka.xls*"))
    rows, totals, checks = [], {}, []
    for sh in pd.ExcelFile(path).sheet_names:
        if not re.match(r"^\d{5}_", str(sh)):
            continue
        r, t = read_sheet(path, sh)
        rows += r
        totals[str(sh)] = t
    df = pd.DataFrame(rows)
    code = df["コード"].astype(int)
    df["種別"] = ["県" if c % 1000 == 0 else ("市町" if c % 10 == 0 or not str(n).endswith("区") else "区") for c, n in zip(code, df["市区町村"])]
    df.loc[df["市区町村"].str.endswith("区") & (code % 10 != 0), "種別"] = "区"
    df["親の市"] = df["市区町村"].where(df["種別"] != "区").fillna(df["市区町村"].str.extract(r"^(.+?市)", expand=False))
    df.loc[df["種別"] != "区", "親の市"] = ""
    # 検算
    for sh, t in totals.items():
        name = sh.split("_", 1)[1]
        g = df[df["市区町村"] == name].groupby("年")["人口"].sum()
        for y, v in t.items():
            checks.append({"検算": "年齢階級の合計＝総数", "範囲": name, "年": y, "表の値": v, "合計": g.get(y), "結果": "一致" if g.get(y) == v else "不一致"})
    tot = df.groupby(["種別", "市区町村", "親の市", "年"])["人口"].sum().reset_index()
    pref = tot[tot["種別"] == "県"].set_index("年")["人口"]
    muni = tot[tot["種別"] == "市町"].groupby("年")["人口"].sum()
    for y in pref.index:
        checks.append({"検算": "市町の合計＝県", "範囲": "静岡県", "年": y, "表の値": pref[y], "合計": muni.get(y), "結果": "一致" if pref[y] == muni.get(y) else "不一致"})
    for city in tot.loc[tot["種別"] == "区", "親の市"].unique():
        c = tot[(tot["市区町村"] == city)].set_index("年")["人口"]
        w = tot[(tot["種別"] == "区") & (tot["親の市"] == city)].groupby("年")["人口"].sum()
        for y in c.index:
            checks.append({"検算": "区の合計＝市", "範囲": city, "年": y, "表の値": c[y], "合計": w.get(y), "結果": "一致" if c[y] == w.get(y) else "不一致"})
    OUT.mkdir(parents=True, exist_ok=True)
    df = df[["コード", "市区町村", "種別", "親の市", "年", "年齢階級", "人口"]]
    df["人口"] = df["人口"].round(0).astype("Int64")
    df.to_csv(OUT / "ipss_suikei_shizuoka.csv", index=False, encoding="utf-8-sig")
    ck = pd.DataFrame(checks)
    ck.to_csv(OUT / "ipss_suikei_check.csv", index=False, encoding="utf-8-sig")
    print(f"行 {len(df):,}（{df['市区町村'].nunique()} 地域、{df['年'].min()}～{df['年'].max()}年、{df['年齢階級'].nunique()} 階級）")
    print(df.groupby("種別")["市区町村"].nunique().to_dict())
    print("検算:", ck["結果"].value_counts().to_dict())
    bad = ck[ck["結果"] != "一致"]
    if len(bad):
        print(bad.head(20).to_string())


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
大学基本情報「(8-D) 学科別学生数｜入学志願者数｜入学者数」の Excel から、
静岡県内にある国公立大学の学部ごとの学生数・入学者数を表に整える。

元の Excel の形：
  ・1つのシート（08_D）に全国の国公立大学の学科が並ぶ。4行目が列名（年度・学校コード・学部番号・所在地・大学名・…・学部名・学科・符号・
    1年_男 … 6年_女・計_男・計_女・志願者_男・志願者_女・入学者_男・入学者_女）。
  ・学部ごとに「学科＝計」の行がある。
  ・所在地は「凡例」シートの番号（22＝静岡、64＝静岡市、66＝浜松市 など）。学部ごとに付いているので、キャンパスの市が分かる。

出力（data/processed/）：
  niad_daigaku_shizuoka.csv … 年度・大学名・所在地・学部名・1～6年・学生数・入学者数（男女計）
  niad_daigaku_check.csv    … 検算（学部の「計」の行＝学科の合計）

出典：独立行政法人大学改革支援・学位授与機構「大学基本情報」
"""
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/niad_daigaku")
OUT = Path("data/processed")
PREF = "静岡"


def read(path):
    raw = pd.read_excel(path, sheet_name=0, header=None)
    head = next(i for i in range(10) if "学部名" in raw.iloc[i].astype(str).tolist() and "1年_男" in raw.iloc[i].astype(str).tolist())
    d = raw.iloc[head + 1:].copy()
    d.columns = raw.iloc[head].astype(str).tolist()
    legend = pd.read_excel(path, sheet_name="凡例", header=None)
    # 凡例：所在地の番号 → 名前（先頭の2列）
    loc = {}
    for a, b in legend.iloc[:, :2].itertuples(index=False):
        try:
            loc[int(float(a))] = str(b).strip()
        except (TypeError, ValueError):
            pass
    return d, loc


def main():
    rows, checks = [], []
    for p in sorted(RAW.glob("8D_*.xls*")):
        d, loc = read(p)
        d["所在地名"] = pd.to_numeric(d["所在地"], errors="coerce").map(loc)
        num = [c for c in d.columns if c.endswith(("_男", "_女"))]
        d[num] = d[num].apply(pd.to_numeric, errors="coerce").fillna(0)
        # 静岡県内の学部（所在地が 静岡・静岡市・浜松市）
        d = d[d["所在地名"].isin([PREF, "静岡市", "浜松市"])]
        for (y, univ, place, fac), g in d.groupby(["年度", "大学名", "所在地名", "学部名"], dropna=False):
            tot = g[g["学科"].astype(str).str.strip() == "計"]
            det = g[g["学科"].astype(str).str.strip() != "計"]
            r = {"年度": int(y), "大学名": str(univ).strip(), "所在地": "静岡県（その他）" if place == PREF else place, "学部名": str(fac).strip()}
            src = tot if len(tot) else det
            for k in range(1, 7):
                r[f"{k}年"] = int(src[[f"{k}年_男", f"{k}年_女"]].sum().sum())
            r["学生数"] = int(src[["計_男", "計_女"]].sum().sum())
            r["入学者数"] = int(src[["入学者_男", "入学者_女"]].sum().sum())
            rows.append(r)
            if len(tot):
                ok = int(det[["計_男", "計_女"]].sum().sum()) == r["学生数"]
                checks.append({"年度": r["年度"], "大学名": r["大学名"], "学部名": r["学部名"], "計の行": r["学生数"],
                               "学科の合計": int(det[["計_男", "計_女"]].sum().sum()), "検算": "一致" if ok else "不一致"})
    df = pd.DataFrame(rows).sort_values(["年度", "大学名", "所在地", "学部名"])
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "niad_daigaku_shizuoka.csv", index=False, encoding="utf-8-sig")
    ck = pd.DataFrame(checks)
    ck.to_csv(OUT / "niad_daigaku_check.csv", index=False, encoding="utf-8-sig")
    print(f"学部の行 {len(df)}（{df['年度'].min()}～{df['年度'].max()}年度）")
    print(df.groupby(["年度", "大学名", "所在地"])[["学生数", "入学者数"]].sum().unstack("年度").to_string())
    print("検算:", ck["検算"].value_counts().to_dict())


if __name__ == "__main__":
    main()

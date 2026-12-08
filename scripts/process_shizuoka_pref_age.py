# -*- coding: utf-8 -*-
"""
data/raw/shizuoka_pref_age/ の「静岡県年齢別人口」Excel を、分析に使える CSV に整える。

出力（data/processed/）:
  pref_age_shichoson.csv   年（10月1日現在）× 市区町村 × 年齢（各歳）の人口（男女計）
      列：年, 市区町村, 種別（県・市町・区）, 親の市, 年齢, 人口
      市区町村は「静岡市」「静岡市葵区」「清水町」のように、郡名を付けない名前にそろえる
  pref_age_check.csv       検算（市町の合計＝県計、区の合計＝市）

出典：静岡県「静岡県年齢別人口推計」（クリエイティブ・コモンズ表示 2.1）
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/shizuoka_pref_age")
OUT = Path("data/processed")


def main():
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    frames = []
    for name in sorted(manifest["files"]):
        d = pd.read_excel(RAW / name, sheet_name=0, header=0)
        d.columns = [str(c).strip() for c in d.columns]
        d = d[d["区別"].astype(str).str.strip() == "総数"].copy()
        d["年"] = pd.to_datetime(d["年月日"]).dt.year
        ages = [c for c in d.columns if re.fullmatch(r"\d+歳(以上)?", c)]
        # 種別と親の市：区の行は、直前に出てきた市の行に属する
        kinds, parents, names, parent = [], [], [], ""
        for raw in d["市町村名"].astype(str).str.strip():
            if raw.startswith("県計"):
                kinds.append("県"); parents.append(""); names.append("静岡県"); parent = ""
            elif raw.endswith("区"):
                kinds.append("区"); parents.append(parent); names.append(parent + raw)
            else:
                n = re.sub(r"^.+?郡", "", raw)
                kinds.append("市町"); parents.append(""); names.append(n)
                parent = n if n.endswith("市") else ""
        d["市区町村"], d["種別"], d["親の市"] = names, kinds, parents
        long = d.melt(id_vars=["年", "市区町村", "種別", "親の市"], value_vars=ages, var_name="年齢", value_name="人口")
        long["年齢"] = long["年齢"].str.replace("歳以上", "").str.replace("歳", "").astype(int)
        frames.append(long)
    a = pd.concat(frames, ignore_index=True)
    a = a.drop_duplicates(["年", "市区町村", "年齢"], keep="last")
    a["人口"] = pd.to_numeric(a["人口"], errors="coerce").fillna(0).astype(int)
    OUT.mkdir(parents=True, exist_ok=True)
    a.sort_values(["年", "種別", "市区町村", "年齢"]).to_csv(OUT / "pref_age_shichoson.csv", index=False, encoding="utf-8-sig")

    checks = []
    for y, g in a.groupby("年"):
        pref = g[g["種別"] == "県"].set_index("年齢")["人口"]
        muni = g[g["種別"] == "市町"].groupby("年齢")["人口"].sum()
        checks.append({"年": y, "検算": "市町の合計＝県計（全年齢）", "合計": int(muni.sum()), "比べる値": int(pref.sum())})
        checks.append({"年": y, "検算": "市町の合計＝県計（18歳）", "合計": int(muni.get(18, 0)), "比べる値": int(pref.get(18, 0))})
        for city, w in g[g["種別"] == "区"].groupby("親の市"):
            c = g[(g["市区町村"] == city)]["人口"].sum()
            checks.append({"年": y, "検算": f"{city}の区の合計＝{city}", "合計": int(w["人口"].sum()), "比べる値": int(c)})
    c = pd.DataFrame(checks)
    c["判定"] = (c["合計"] == c["比べる値"]).map({True: "一致", False: "不一致"})
    c.to_csv(OUT / "pref_age_check.csv", index=False, encoding="utf-8-sig")
    ng = c[c["判定"] != "一致"]
    print(f"年 {sorted(a['年'].unique())}、市区町村 {a['市区町村'].nunique()}、行 {len(a)}、検算 {len(c)} 項目（不一致 {len(ng)}）")
    if len(ng):
        print(ng.to_string(index=False), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

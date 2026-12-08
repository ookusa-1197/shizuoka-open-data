# -*- coding: utf-8 -*-
"""
保存した県警ページ（data/raw/shizuoka_police/jikosharitsu.html）から、
免許の種類別・年別・教習所別の「運転免許取得者数・事故人員・事故者率」を読み取り、CSV に整える。

ページの構成：免許の種類ごとに見出し（h2）があり、その下に年ごとの表がある。
年は、表の見出し（caption）か、表の直前の「令和○年取得」から読む。

出力（data/processed/）:
  shizuoka_police_kyoshusho.csv   全免許の種類（免許の種類×年×教習所）
  police_futsu.csv                普通自動車免許だけ（番号・教習所・年・取得者数）
  shizuoka_police_check.csv       検算（教習所の合計＝表の「合計」行）

空欄（その年に取得者がいない・公表なし）は空欄のまま残し、0 にしない。
"""
import re
import sys
from pathlib import Path

import lxml.html
import pandas as pd

SRC = Path("data/raw/shizuoka_police/jikosharitsu.html")
OUT = Path("data/processed")
ERA = {"令和": 2018, "平成": 1988}


def text(e):
    return " ".join(e.text_content().split())


def year_of(s):
    m = re.search(r"(令和|平成)(元|\d+)年", s or "")
    if not m:
        return None
    return ERA[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))


def num(s):
    s = s.replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def main():
    doc = lxml.html.parse(str(SRC)).getroot()
    rows, checks = [], []
    for h in doc.iter("h2"):
        kind = text(h)
        if not kind.endswith("免許"):
            continue
        last_label = None
        for e in h.itersiblings():
            if e.tag == "h2":
                break
            if e.tag != "table":
                if year_of(text(e)):
                    last_label = text(e)
                continue
            cap = e.find("caption")
            label = text(cap) if cap is not None else last_label
            last_label = None
            y = year_of(label)
            if y is None:
                sys.exit(f"{kind} の表の年が読めません。ページの構成が変わった可能性があります。")
            total = None
            for tr in e.findall(".//tr")[1:]:
                cells = [text(c) for c in tr]
                if len(cells) < 4:
                    continue
                name = cells[0]
                m = re.match(r"^(\d+)\s*(.+)$", name)
                if m:
                    rows.append({"免許の種類": kind, "年": y, "番号": int(m.group(1)), "教習所": m.group(2).strip(),
                                 "取得者数": num(cells[1]), "事故人員": num(cells[2]), "事故者率": num(cells[3])})
                elif name == "合計":
                    total = num(cells[1])
            got = sum(r["取得者数"] or 0 for r in rows if r["免許の種類"] == kind and r["年"] == y)
            checks.append({"免許の種類": kind, "年": y, "教習所の合計": got, "表の合計行": total,
                           "判定": "一致" if total is not None and abs(got - total) < 0.5 else "不一致"})

    d = pd.DataFrame(rows)
    if d.duplicated(["免許の種類", "年", "教習所"]).any():
        sys.exit("同じ免許・年・教習所の行が重複しています。ページの構成を確認してください。")
    OUT.mkdir(parents=True, exist_ok=True)
    for c in ["取得者数", "事故人員"]:
        d[c] = d[c].astype("Int64")
    d.sort_values(["免許の種類", "年", "番号"]).to_csv(OUT / "shizuoka_police_kyoshusho.csv", index=False, encoding="utf-8-sig")
    f = d[d["免許の種類"] == "普通自動車免許"][["番号", "教習所", "年", "取得者数"]].sort_values(["年", "番号"])
    f.to_csv(OUT / "police_futsu.csv", index=False, encoding="utf-8-sig")
    c = pd.DataFrame(checks)
    c.to_csv(OUT / "shizuoka_police_check.csv", index=False, encoding="utf-8-sig")
    ng = c[c["判定"] != "一致"]
    print(f"免許の種類 {d['免許の種類'].nunique()}、年 {sorted(d['年'].unique())}、行 {len(d)}、検算 {len(c)} 表（不一致 {len(ng)}）")
    if len(ng):
        print(ng.to_string(index=False), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

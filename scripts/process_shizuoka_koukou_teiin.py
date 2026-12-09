# -*- coding: utf-8 -*-
"""
静岡県公立高校の「志願状況（志願変更後）」の PDF から、学校・学科ごとの募集定員を表に整える。

PDF の形：
  ・「全日制」「特別選抜」「定時制」「単位制による定時制（春季選抜）」の順に表が並ぶ。特別選抜は学校の重複になるので読まない。
  ・学校の行：「会場番号 学校名 科名 募集定員 志願者数 志願倍率」。同じ学校の2つ目からの学科は「科名 募集定員 志願者数 志願倍率」。
  ・学校裁量枠などの選抜段階の行（「Ⅰ (13％程度) 16 9 0.56」など）は内数なので読まない。
  ・併設型中高一貫校（沼津市立沼津・清水南・浜松西）の募集定員は、中等部からの入学予定者を除いた数が括弧付きで書かれている。

出力（data/processed/）：
  shizuoka_koukou_teiin.csv … 入学年度・課程・会場番号・学校名・科名・募集定員・志願者数・併設型・中等部からの入学予定者
                              （併設型の1学年の人数は、募集定員＋中等部からの入学予定者）
  shizuoka_koukou_check.csv … 検算（学校・学科の合計＝表の合計行）

出典：静岡県教育委員会「公立高等学校入学者選抜関係発表資料」（志願状況（志願変更後））
"""
import re
from pathlib import Path

import pandas as pd
import pdfplumber

RAW = Path("data/raw/shizuoka_koukou")
OUT = Path("data/processed")
NUM = r"(\(?\d+\)?|－|―|-)"
SCHOOL = re.compile(rf"^(\d+)\s+(\S+)\s+(.+?)\s+{NUM}\s+{NUM}\s+([\d.]+|－|―|-)$")
# 学科の全員を学校裁量枠で選ぶ学科は「芸術 Ⅰ (100％) 40 38 0.95」のように書かれる
ALL = r"(?:Ⅰ\s*[(（]100％[)）]\s+)?"
# 学科名にローマ数字が付く学科もある（「産業マネジメントⅠ 40 40 1.00」）。選抜段階の行（「Ⅰ (15％程度) …」）は括弧があるので当たらない
DEPT = re.compile(rf"^([^\s()（）]+)\s+{ALL}{NUM}\s+{NUM}\s+([\d.]+|－|―|-)$")
# 定時制：「下田 普通 40 9 0.23」（会場番号なし）
TEIJI = re.compile(rf"^([^\s()（）ⅠⅡⅢⅣ\d]+)\s+([^\s()（）ⅠⅡⅢⅣ]+)\s+{NUM}\s+{NUM}\s+([\d.]+|－|―|-)$")
# 学校名の続き（「102 静岡市立 普通 …」の次の行の「清水桜が丘 海外 (若干名) …」）
CONT = re.compile(r"^([^\s\d()（）ⅠⅡⅢⅣ・･]+)(?:\s+(?:海外|外国|長期|県外|連携|Ⅰ|Ⅱ|Ⅲ)\b.*)?$")
# 単位制による定時制：「三島長陵 普通 140 130 0.93」、年によって「三島長陵 普通 入学者選抜（…） 180 104 132 0.73」
TANI = re.compile(r"^(\S+)\s+(普通|総合|\S+科)\s+(?:入学者選抜（[^）]*）\s+)?(\d+)\s+(\d+)")
TOTAL = re.compile(r"^(?:公立)?合計\s+(\d+)\s+(\d+)")


def num(s):
    s = str(s).strip("()")
    return int(s) if s.isdigit() else None


def parse(path, year):
    rows, totals = [], {}
    section, school, no = None, None, None
    full_text = ""
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            full_text += (page.extract_text() or "") + "\n"
            lines = [l.strip() for l in (page.extract_text() or "").split("\n") if l.strip()]
            if not lines:
                continue
            title = lines[0]
            if "特別選抜" in title:
                section = None
                continue
            for l in lines[1:4]:
                if l in ("全日制", "定時制") or l.startswith("単位制による定時制"):
                    section = "単位制による定時制" if l.startswith("単位制") else l
            if section is None:
                continue
            prev = None  # 直前の行で読んだもの
            for l in lines:
                if prev == "school" and not rows[-1]["科名"].endswith(("・", "･")):
                    c = CONT.match(l)
                    if c and c.group(1) not in ("海外", "外国", "長期", "県外", "連携") and not DEPT.match(l):
                        for r in rows:  # 同じ学校の行の学校名を直す
                            if r["入学年度"] == year and r["会場番号"] == no and r["学校名"] == school:
                                r["学校名"] = school + c.group(1)
                        school += c.group(1)
                prev = None
                t = TOTAL.match(l)
                if t:
                    totals[section] = int(t.group(1))
                    continue
                if section == "単位制による定時制":
                    m = TANI.match(l)
                    if m and not l.startswith(("入学者選抜", "編入学", "転入学")):
                        rows.append({"入学年度": year, "課程": section, "会場番号": None, "学校名": m.group(1), "科名": m.group(2),
                                     "募集定員": int(m.group(3)), "志願者数": int(m.group(4)), "併設型": False})
                    continue
                if section == "定時制":
                    m = TEIJI.match(l)
                    if m and m.group(1) not in ("合計", "公立合計"):
                        school, no = m.group(1), None
                        rows.append({"入学年度": year, "課程": section, "会場番号": None, "学校名": school, "科名": m.group(2),
                                     "募集定員": num(m.group(3)), "志願者数": num(m.group(4)), "併設型": False})
                        continue
                m = SCHOOL.match(l)
                if m:
                    no, school = int(m.group(1)), m.group(2)
                    teiin = m.group(4)
                    dept = re.sub(r"\s*Ⅰ\s*[(（]100％[)）]$", "", m.group(3))
                    rows.append({"入学年度": year, "課程": section, "会場番号": no, "学校名": school, "科名": dept,
                                 "募集定員": num(teiin), "志願者数": num(m.group(5)), "併設型": teiin.startswith("(")})
                    prev = "school"
                    continue
                m = DEPT.match(l)
                if m and school and m.group(1) not in ("合計", "公立合計") and num(m.group(2)) is not None:
                    rows.append({"入学年度": year, "課程": section, "会場番号": no, "学校名": school, "科名": m.group(1),
                                 "募集定員": num(m.group(2)), "志願者数": num(m.group(3)), "併設型": m.group(2).startswith("(")})
    # 併設型中高一貫校：注記「…中等部からの入学予定者数（沼津市立沼津普通科66人、清水南普通科95人、同芸術科７人、…）を除いて…」
    note = re.sub(r"\s", "", full_text).translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    m = re.search(r"入学予定者数（(.+?)）を除いて", note)
    extra, last = {}, None
    for name, dept, n in re.findall(r"(同|[^、（]+?)(普通|芸術|理数)科(\d+)人", m.group(1) if m else ""):
        name = last if name == "同" else name
        last = name
        extra[(name, dept)] = int(n)
    for r in rows:
        r["中等部からの入学予定者"] = extra.get((r["学校名"], r["科名"])) if r["併設型"] else None
    if any(r["併設型"] for r in rows) and len(extra) == 0:
        raise SystemExit(f"{path.name}：併設型の注記（中等部からの入学予定者数）が読めませんでした。PDF の形が変わった可能性があります。")
    return rows, totals


def main():
    rows, checks = [], []
    for p in sorted(RAW.glob("shigan_*.pdf")):
        year = int(re.search(r"(\d{4})", p.stem).group(1))
        r, totals = parse(p, year)
        rows += r
        d = pd.DataFrame(r)
        for sec, tot in totals.items():
            s = d[d["課程"] == sec]["募集定員"].sum()
            checks.append({"入学年度": year, "課程": sec, "表の合計行": tot, "学校・学科の合計": int(s),
                           "学校数": d[d["課程"] == sec]["学校名"].nunique(), "検算": "一致" if s == tot else "不一致"})
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "shizuoka_koukou_teiin.csv", index=False, encoding="utf-8-sig")
    ck = pd.DataFrame(checks)
    ck.to_csv(OUT / "shizuoka_koukou_check.csv", index=False, encoding="utf-8-sig")
    print(f"学科の行 {len(df):,}（{df['入学年度'].min()}～{df['入学年度'].max()}年度入学）")
    print(ck.to_string(index=False))


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
浜松市「町字別・年齢別人口表」のページから、区ごとの町字別・年齢別人口の Excel（10月1日現在）を取得する。

ページには年ごとに表があり、行が「浜松市」と各区、列が「4月1日現在」「10月1日現在」で、
各セルに Excel と PDF のリンクがある。リンクの文字は「（Excel：○KB）」だけなので、
ファイル名を決め打ちにせず、表の見出し（年）・行（区）・列（日付）から対象を読み取る。
取得済みのファイルは再ダウンロードしない。リクエストの間は数秒空ける。

  ・2023年までは旧7区（中区・東区・西区・南区・北区・浜北区・天竜区）、2024年からは新3区（中央区・浜名区・天竜区）。
  ・「浜松市」の行は市全体の表（検算に使う）。

出典：浜松市「町字別・年齢別人口表」

使い方:
    python scripts/fetch_hamamatsu_age.py --since 2020
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

import lxml.html

BASE = "https://www.city.hamamatsu.shizuoka.jp/gyousei/library/1_jinkou-setai/"
PAGES = [BASE + "007_nenreibetsu.html", BASE + "007_past_nenreibetsu2.html"]  # 最新の年／過去（平成29年～）
OUT_DIR = Path("data/raw/hamamatsu_city_age")
MANIFEST = OUT_DIR / "manifest.json"
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"
ERA = {"平成": 1988, "令和": 2018}
MONTH = "10月1日"  # 県の年齢別人口推計（10月1日）とそろえる


def get(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=60) as r:
        return r.read()


def year_of(text):
    """「令和7年（2025年）」「令和8年(2026年)」「平成31年（令和元年）（2019年）」などから西暦を読む"""
    t = text.translate(str.maketrans("０１２３４５６７８９（）", "0123456789()"))
    m = re.search(r"(20\d\d)年", t)
    if m:
        return int(m.group(1))
    m = re.search(r"(平成|令和)(\d+|元)年", t)
    if m:
        return ERA[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))
    return None


def heading_before(table):
    """表の直前にある見出し（h2～h4・caption）の文字"""
    cap = table.find(".//caption")
    if cap is not None and year_of(cap.text_content()):
        return cap.text_content()
    for el in table.itersiblings(preceding=True):
        if el.tag in ("h2", "h3", "h4"):
            return el.text_content()
        hs = el.xpath(".//h2|.//h3|.//h4")
        if hs:
            return hs[-1].text_content()
    parent = table.getparent()
    return heading_before(parent) if parent is not None and parent.tag not in ("body", "html") else ""


def targets_in(page_url, html, since):
    doc = lxml.html.fromstring(html)
    out = []
    for table in doc.iter("table"):
        rows = table.xpath(".//tr")
        if not rows:
            continue
        head = [c.text_content().strip() for c in rows[0].xpath("./th|./td")]
        cols = [i for i, h in enumerate(head) if MONTH in h.replace(" ", "")]
        if not cols:
            continue
        year = year_of(heading_before(table)) or year_of(" ".join(head))
        if not year or year < since:
            continue
        for tr in rows[1:]:
            cells = tr.xpath("./th|./td")
            if len(cells) <= max(cols):
                continue
            ward = re.sub(r"\s", "", cells[0].text_content())
            if not ward.endswith(("区", "市")):
                continue
            for i in cols:
                for a in cells[i].xpath(".//a[@href]"):
                    href = a.get("href")
                    if re.search(r"\.xlsx?$", href, re.I) and "Excel" in a.text_content():
                        url = urljoin(page_url, href)
                        out.append({"year": year, "date": f"{year}-10-01", "ward": ward, "url": url,
                                    "link_text": a.text_content().strip(), "page": page_url})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=2020)
    a = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"source_pages": PAGES, "files": {}}
    targets = []
    for i, page in enumerate(PAGES):
        if i:
            time.sleep(3)
        targets += targets_in(page, get(page).decode("utf-8", errors="replace"), a.since)
    if not targets:
        sys.exit("対象のリンクが見つかりませんでした。ページの構成が変わった可能性があります。")
    seen, new = set(), 0
    for t in sorted(targets, key=lambda t: (t["year"], t["ward"])):
        name = f"{t['date']}_{t['ward']}{Path(t['url']).suffix.lower()}"
        if name in seen:
            continue
        seen.add(name)
        path = OUT_DIR / name
        if path.exists() and name in manifest["files"]:
            continue
        time.sleep(3)
        body = get(t["url"])
        path.write_bytes(body)
        manifest["files"][name] = {**t, "bytes": len(body), "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        new += 1
        print(f"取得: {name}  <- {t['url']}")
    years = sorted({t["year"] for t in targets})
    print(f"対象 {len(seen)} 件（{years[0]}～{years[-1]}年の10月1日）、新規取得 {new} 件")
    if new:
        manifest["files"] = dict(sorted(manifest["files"].items()))
        manifest["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

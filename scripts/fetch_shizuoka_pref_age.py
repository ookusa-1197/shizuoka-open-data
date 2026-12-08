# -*- coding: utf-8 -*-
"""
統計センターしずおか「静岡県年齢別人口（昭和60年から）」ページから、
市区町村別・年齢（各歳）別人口の Excel を取得する。

ページには5年ごとのファイル（例「静岡県年齢別人口R2～R6」）が並んでいる。
ファイル名を決め打ちにせず、リンク文字から対象の年を読み取り、指定年以降を含むファイルだけを取得する。
取得済みのファイルは再ダウンロードしない。

出典：静岡県「静岡県年齢別人口推計」（クリエイティブ・コモンズ表示 2.1）

使い方:
    python scripts/fetch_shizuoka_pref_age.py --since 2020
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

PAGE_URL = "https://toukei.pref.shizuoka.jp/jinkoushugyouhan/data/02-040/60-28nenreibetu.html"
OUT_DIR = Path("data/raw/shizuoka_pref_age")
MANIFEST = OUT_DIR / "manifest.json"
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"
ERA = {"S": 1925, "H": 1988, "R": 2018, "昭和": 1925, "平成": 1988, "令和": 2018}


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._text).strip()))
            self._href = None


def get(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=60) as r:
        return r.read()


def years_in(text):
    """「R2～R6」「Ｈ27～R1」などから (開始年, 終了年) を読む"""
    t = text.translate(str.maketrans("ＳＨＲ０１２３４５６７８９", "SHR0123456789"))
    found = re.findall(r"(S|H|R)\s*(\d+)", t)
    ys = [ERA[e] + int(n) for e, n in found]
    return (min(ys), max(ys)) if ys else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=2020)
    a = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"source_page": PAGE_URL, "files": {}}
    html = get(PAGE_URL).decode("utf-8", errors="replace")
    p = LinkParser()
    p.feed(html)
    targets = []
    for href, text in p.links:
        if not href or not re.search(r"\.xlsx?$", href, re.I) or "年齢別人口" not in text:
            continue
        span = years_in(text)
        if not span or span[1] < a.since:
            continue
        ext = Path(href).suffix.lower()
        targets.append((f"pref_age_{span[0]}-{span[1]}{ext}", urljoin(PAGE_URL, href), text, span))
    if not targets:
        sys.exit("対象のリンクが見つかりませんでした。ページの構成が変わった可能性があります。")
    new = 0
    for name, url, text, span in sorted(set(targets)):
        path = OUT_DIR / name
        if path.exists() and name in manifest["files"]:
            continue
        body = get(url)
        path.write_bytes(body)
        manifest["files"][name] = {"url": url, "link_text": text, "years": f"{span[0]}-{span[1]}", "bytes": len(body),
                                   "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        new += 1
        print(f"取得: {name}  <- {url}")
        time.sleep(3)
    if new:
        manifest["files"] = dict(sorted(manifest["files"].items()))
        manifest["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"対象 {len(set(targets))} 件、新規取得 {new} 件")


if __name__ == "__main__":
    main()

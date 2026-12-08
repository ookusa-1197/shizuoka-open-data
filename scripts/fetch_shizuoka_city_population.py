# -*- coding: utf-8 -*-
"""
静岡市「5歳階級別・町名別等人口」ページから、次の Excel を取得する。

  - 5歳階級別・町名別人口       （町名ごと、5歳刻み、3か月ごと）
  - 1歳階級別・静岡市区別人口   （区ごと、1歳刻み、3か月ごと）

ファイル名は年によって付け方が違うため、決め打ちにせず、ページのリンク文字
（例「5歳階級別・町名別人口令和7年3月データ」）から対象と時点を読み取る。
取得済みのファイルは再ダウンロードしない。

使い方:
    python scripts/fetch_shizuoka_city_population.py --since 2020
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

PAGE_URL = "https://www.city.shizuoka.lg.jp/000_001587.html"
OUT_DIR = Path("data/raw/shizuoka_city")
MANIFEST = OUT_DIR / "manifest.json"
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"
WAIT_SECONDS = 3

# リンク文字 → データの種類
DATASETS = {
    "5歳階級別・町名別人口": "machi_5sai",
    "1歳階級別・静岡市区別人口": "ku_1sai",
}
ERA = {"令和": 2018, "平成": 1988}


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._text).strip()))
            self._href = None


def get(url: str) -> bytes:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=60) as r:
        return r.read()


def parse_point(text: str):
    """リンク文字から (西暦年, 月) を読む。例: 令和7年3月 / 令和8年9月30日 / 令和元年12月"""
    m = re.search(r"(令和|平成)(元|\d+)年(\d+)月", text)
    if not m:
        return None
    n = 1 if m.group(2) == "元" else int(m.group(2))
    return ERA[m.group(1)] + n, int(m.group(3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=2020, help="この西暦年以降の時点を取得")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"source_page": PAGE_URL, "files": {}}

    html = get(PAGE_URL).decode("utf-8", errors="replace")
    p = LinkParser()
    p.feed(html)

    targets = []
    for href, text in p.links:
        if not href or not re.search(r"\.xlsx?$", href, re.I):
            continue
        kind = next((v for k, v in DATASETS.items() if k in text), None)
        point = parse_point(text)
        if not kind or not point or point[0] < args.since:
            continue
        url = urljoin(PAGE_URL, href)
        ext = Path(href).suffix.lower()
        name = f"{kind}_{point[0]}-{point[1]:02d}{ext}"
        targets.append((name, url, text, point))

    if not targets:
        print("対象のリンクが見つかりませんでした。ページの構成が変わった可能性があります。", file=sys.stderr)
        sys.exit(1)

    new = 0
    for name, url, text, point in sorted(set(targets)):
        path = OUT_DIR / name
        if path.exists() and name in manifest["files"]:
            continue
        body = get(url)
        path.write_bytes(body)
        manifest["files"][name] = {
            "url": url,
            "link_text": text,
            "point": f"{point[0]}-{point[1]:02d}",
            "bytes": len(body),
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        new += 1
        print(f"取得: {name}  <- {url}")
        time.sleep(WAIT_SECONDS)

    # 新しく取得したときだけ記録を書き換える（確認しただけで保存が増えないように）
    if new:
        manifest["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        manifest.pop("checked_at", None)
        manifest["files"] = dict(sorted(manifest["files"].items()))
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"対象 {len(set(targets))} 件、新規取得 {new} 件")


if __name__ == "__main__":
    main()

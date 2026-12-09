# -*- coding: utf-8 -*-
"""
大学改革支援・学位授与機構「大学基本情報」（国公立大学・短期大学のデータ）から、
各年の「(8-D) 学科別学生数｜入学志願者数｜入学者数」の Excel を取得する。

ファイル名を決め打ちにせず、一覧ページのリンク文字から年のページを、
年のページの「(8-D) 学科別学生数」の行からファイルを探す。
取得済みのファイルは再ダウンロードしない。リクエストの間は数秒空ける。

出典：独立行政法人大学改革支援・学位授与機構「大学基本情報」

使い方:
    python scripts/fetch_niad_daigaku.py --since 2021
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

INDEX = "https://portal.niad.ac.jp/ptrt/table.html"
OUT_DIR = Path("data/raw/niad_daigaku")
MANIFEST = OUT_DIR / "manifest.json"
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"


def get(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=120) as r:
        return r.read()


def doc(url):
    return lxml.html.fromstring(get(url).decode("utf-8", errors="replace"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=2021)
    a = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"source_page": INDEX, "files": {}}
    years = {}
    for el in doc(INDEX).iter("a"):
        m = re.search(r"(20\d\d)\s*[（(]\s*[RH]\d+\s*[)）]", re.sub(r"\s", "", el.text_content()))
        if m and el.get("href"):
            years[int(m.group(1))] = urljoin(INDEX, el.get("href"))
    years = {y: u for y, u in years.items() if y >= a.since}
    if not years:
        sys.exit("年のページが見つかりませんでした。ページの構成が変わった可能性があります。")
    new = 0
    for year, page in sorted(years.items()):
        time.sleep(3)
        hit = None
        for li in doc(page).iter("li", "tr"):
            text = re.sub(r"\s", "", li.text_content())
            if "8-D" in text.replace("－", "-") and "学科別学生数" in text:
                for x in li.iter("a"):
                    if x.get("href", "").lower().endswith((".xlsx", ".xls")):
                        hit = (urljoin(page, x.get("href")), text)
                        break
            if hit:
                break
        if not hit:
            print(f"{year}年：(8-D) のファイルが見つかりませんでした（{page}）")
            continue
        url, text = hit
        name = f"8D_{year}{Path(url).suffix.lower()}"
        path = OUT_DIR / name
        if path.exists() and name in manifest["files"]:
            continue
        time.sleep(3)
        body = get(url)
        path.write_bytes(body)
        manifest["files"][name] = {"年": year, "url": url, "row_text": text, "page": page, "bytes": len(body),
                                   "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        new += 1
        print(f"取得: {name}（{len(body)/1e6:.1f} MB） <- {url}")
    print(f"年のページ {len(years)} 件（{min(years)}～{max(years)}年）、新規取得 {new} 件")
    if new:
        manifest["files"] = dict(sorted(manifest["files"].items()))
        manifest["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

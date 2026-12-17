# -*- coding: utf-8 -*-
"""
国立社会保障・人口問題研究所『日本の地域別将来推計人口（令和5(2023)年推計）』から、
静岡県の「都道府県・市区町村別の男女・年齢(5歳)階級別将来推計人口」のファイルを取得する。

ファイル名を決め打ちにせず、都道府県の一覧ページのリンク文字（「静岡県」）からファイルを探す。
リンク先が Excel でなくページのときは、そのページの Excel のリンクを探す。
取得済みのファイルは再ダウンロードしない。リクエストの間は数秒空ける。

出典：国立社会保障・人口問題研究所「日本の地域別将来推計人口（令和5(2023)年推計）」

使い方:
    python scripts/fetch_ipss_suikei.py
"""
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

import lxml.html

INDEX = "https://www.ipss.go.jp/pp-shicyoson/j/shicyoson23/3kekka/Municipalities.asp"
PREF = "静岡県"
OUT_DIR = Path("data/raw/ipss_suikei")
MANIFEST = OUT_DIR / "manifest.json"
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"
EXCEL = (".xlsx", ".xls")


def get(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=120) as r:
        return r.read()


def links(url):
    raw = get(url)
    for enc in ("utf-8", "cp932", "euc-jp"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    doc = lxml.html.fromstring(text)
    return [(urljoin(url, a.get("href")), re.sub(r"\s", "", a.text_content())) for a in doc.iter("a") if a.get("href")]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"source_page": INDEX, "files": {}}
    cand = [(h, t) for h, t in links(INDEX) if PREF in t]
    print("一覧ページで見つかったリンク:", cand)
    if not cand:
        sys.exit(f"一覧ページに「{PREF}」のリンクが見つかりませんでした。ページの構成が変わった可能性があります。")
    url, text = cand[0]
    if not url.lower().endswith(EXCEL):  # ページだったら、その中の Excel を探す
        time.sleep(3)
        sub = [(h, t) for h, t in links(url) if h.lower().endswith(EXCEL)]
        print("県のページで見つかった Excel:", sub)
        if not sub:
            sys.exit(f"「{PREF}」のページに Excel のリンクが見つかりませんでした（{url}）")
        url, text = sub[0]
    name = f"suikei2023_shizuoka{Path(url).suffix.lower()}"
    path = OUT_DIR / name
    if path.exists() and manifest["files"].get(name, {}).get("url") == url:
        print("取得済み:", name)
        return
    time.sleep(3)
    body = get(url)
    path.write_bytes(body)
    manifest["files"][name] = {"url": url, "link_text": text, "page": INDEX, "bytes": len(body),
                               "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"取得: {name}（{len(body)/1e6:.1f} MB） <- {url}")


if __name__ == "__main__":
    main()

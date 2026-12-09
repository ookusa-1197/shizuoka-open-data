# -*- coding: utf-8 -*-
"""
静岡県教育委員会「公立高等学校入学者選抜関係発表資料」の各年のページから、
「志願状況（志願変更後）」の PDF（学校・学科ごとの募集定員・志願者数）を取得する。

ファイル名を決め打ちにせず、一覧ページのリンク文字から年のページを探し、
年のページのリンク文字（「志願状況」「志願変更後」を含み「再募集」を含まない）から PDF を探す。
取得済みのファイルは再ダウンロードしない。リクエストの間は数秒空ける。

出典：静岡県教育委員会「公立高等学校入学者選抜関係発表資料」

使い方:
    python scripts/fetch_shizuoka_koukou_teiin.py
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

INDEX = "https://www.pref.shizuoka.jp/kodomokyoiku/school/kyoiku/1003764/1003891/index.html"
OUT_DIR = Path("data/raw/shizuoka_koukou")
MANIFEST = OUT_DIR / "manifest.json"
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"


def get(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=60) as r:
        return r.read()


def links(url):
    doc = lxml.html.fromstring(get(url).decode("utf-8", errors="replace"))
    return [(urljoin(url, a.get("href")), re.sub(r"\s", "", a.text_content())) for a in doc.iter("a") if a.get("href")]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"source_page": INDEX, "files": {}}
    years = {}
    for href, text in links(INDEX):
        m = re.search(r"令和(\d+|元)年度公立高等学校入学者選抜関係発表資料", text)
        if m:
            years[2018 + (1 if m.group(1) == "元" else int(m.group(1)))] = href
    if not years:
        sys.exit("年のページが見つかりませんでした。ページの構成が変わった可能性があります。")
    new = 0
    for year, page in sorted(years.items()):
        time.sleep(3)
        pdf = [(h, t) for h, t in links(page)
               if h.lower().endswith(".pdf") and "志願状況" in t and "変更後" in t and "再募集" not in t]
        if not pdf:
            print(f"{year}年度入学：志願状況（志願変更後）の PDF はまだありません（{page}）")
            continue
        href, text = pdf[0]
        name = f"shigan_{year}.pdf"
        path = OUT_DIR / name
        if path.exists() and name in manifest["files"] and manifest["files"][name]["url"] == href:
            continue
        time.sleep(3)
        body = get(href)
        path.write_bytes(body)
        manifest["files"][name] = {"入学年度": year, "url": href, "link_text": text, "page": page, "bytes": len(body),
                                   "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        new += 1
        print(f"取得: {name}  <- {href}")
    print(f"年のページ {len(years)} 件（{min(years)}～{max(years)}年度入学）、新規取得 {new} 件")
    if new:
        manifest["files"] = dict(sorted(manifest["files"].items()))
        manifest["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

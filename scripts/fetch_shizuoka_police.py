# -*- coding: utf-8 -*-
"""
静岡県警「指定自動車教習所卒業者の事故者率」ページを取得して保存する。
このページには、教習所別・免許の種類別の運転免許取得者数（暦年）が表で載っている。

ページの中身が前回と同じなら保存し直さない。表の読み取り・整形は process_shizuoka_police.py で行う。

使い方:
    python scripts/fetch_shizuoka_police.py
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

PAGE_URL = "https://www.pref.shizuoka.jp/police/shinse/menkyo/kyoshusho/jikosharitsu.html"
OUT_DIR = Path("data/raw/shizuoka_police")
USER_AGENT = "public-statistics-fetcher (GitHub Actions; monthly, low frequency)"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    req = Request(PAGE_URL, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=60) as r:
        body = r.read()
    digest = hashlib.sha256(body).hexdigest()
    manifest_path = OUT_DIR / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if manifest.get("sha256") == digest:
        print("ページは前回から変わっていません。")
        return
    (OUT_DIR / "jikosharitsu.html").write_bytes(body)
    manifest = {
        "source_page": PAGE_URL,
        "file": "jikosharitsu.html",
        "bytes": len(body),
        "sha256": digest,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"保存しました: {OUT_DIR / 'jikosharitsu.html'}（{len(body):,} バイト）")


if __name__ == "__main__":
    main()

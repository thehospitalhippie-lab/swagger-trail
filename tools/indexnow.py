#!/usr/bin/env python3
"""Tell IndexNow search engines (Bing and its partners) which pages changed.

Runs in GitHub Actions after each Pages deploy (.github/workflows/indexnow.yml).
Sends the pages changed by the last commit; if the key file itself is new in that
commit (first run), or --all is passed, sends every URL in the sitemap.
Uses only the standard library. Never fails the build: problems are printed.
"""
import json, re, subprocess, sys, urllib.request, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_cfg = ROOT / "config.json" if (ROOT / "config.json").exists() else ROOT / "tools" / "indexnow.json"
CFG = json.loads(_cfg.read_text(encoding="utf-8"))
PUB = CFG.get("publish_dir", "docs")            # folder GitHub Pages serves ("." for repo root)
KEY = CFG.get("indexnow_key", "")
BASE = (CFG.get("site_url", "").rstrip("/") + CFG.get("base_path", "").rstrip("/")) or CFG.get("site_base", "")
pub_dir = ROOT if PUB in (".", "") else ROOT / PUB

def changed_files():
    r = subprocess.run(["git", "diff", "--name-only", "HEAD~1", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return [f for f in r.stdout.split() if f]

def to_url(path):
    rel = path if PUB in (".", "") else path[len(PUB) + 1:]
    if not rel.endswith("index.html"):
        return None
    rel = rel[: -len("index.html")]
    return f"{BASE}/{rel}"

def sitemap_urls():
    sm = pub_dir / "sitemap.xml"
    return re.findall(r"<loc>([^<]+)</loc>", sm.read_text(encoding="utf-8")) if sm.exists() else []

def main():
    if not KEY or not BASE:
        print("indexnow: no indexnow_key or site URL in config.json; nothing sent"); return
    files = changed_files()
    key_file = (f"{PUB}/" if PUB not in (".", "") else "") + f"{KEY}.txt"
    if "--all" in sys.argv or key_file in files:
        urls = sitemap_urls()
    else:
        pubp = "" if PUB in (".", "") else PUB + "/"
        urls = [u for u in (to_url(f) for f in files if f.startswith(pubp) and "/yeha/" not in "/" + f) if u]
    urls = sorted(set(u for u in urls if u.startswith(BASE + "/")))[:10000]
    if not urls:
        print("indexnow: no page changes to report"); return
    host = re.sub(r"^https?://", "", BASE).split("/")[0]
    body = {"host": host, "key": KEY, "keyLocation": f"{BASE}/{KEY}.txt", "urlList": urls}
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"indexnow: sent {len(urls)} URL(s), HTTP {r.status}")
    except urllib.error.HTTPError as e:
        print(f"indexnow: HTTP {e.code} {e.read()[:300]!r}")
    except Exception as e:  # network trouble must never break publishing
        print(f"indexnow: {e}")

if __name__ == "__main__":
    main()

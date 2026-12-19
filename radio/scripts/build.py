#!/usr/bin/env python3
"""Builds the Kitara Radio site into ./_site (deployed to GitHub Pages).

 - library.json       : songs from GitHub Release assets (+ durations, cached)
 - announcements.json : text announcements turned into speech (edge-tts)
 - news.json/news.mp3 : fresh news bulletin from RSS feeds, read by TTS
Source of truth (edited by the admin site) lives in radio/data/*.json.
"""
import asyncio, datetime as dt, hashlib, html, json, os, pathlib, re, shutil, subprocess, sys, tempfile, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parent
SITE = REPO / "_site"
GEN = SITE / "generated"
CACHE_FILE = ROOT / ".cache" / "durations.json"
TOKEN = os.environ.get("GITHUB_TOKEN")


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def http(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": "kitara-radio", "Accept": "application/vnd.github+json"})
    if TOKEN and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "replace")


def probe(path_or_url):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path_or_url)],
                         capture_output=True, text=True, timeout=120)
    return round(float(out.stdout.strip()), 2)


def nice_title(filename):
    t = re.sub(r"\.mp3$", "", filename, flags=re.I)
    t = re.sub(r"^\d+[_\-. ]+", "", t)
    return t.replace("_", " ").strip()


async def tts(text, voices, path):
    import edge_tts
    last = None
    for v in voices:
        try:
            await edge_tts.Communicate(text, v).save(str(path))
            return True
        except Exception as e:  # try the fallback voice
            last = e
    print("::warning::TTS failed:", last)
    return False


def build_library(settings, cache):
    tracks = []
    for src in settings.get("library_sources", []):
        repo, _, tag = src.partition("@")
        try:
            rel = json.loads(http(f"https://api.github.com/repos/{repo}/releases/tags/{tag}"))
        except Exception as e:
            print(f"::warning::library source {src} failed: {e}")
            continue
        for a in rel.get("assets", []):
            if not a["name"].lower().endswith(".mp3"):
                continue
            url, key = a["browser_download_url"], f'{a["browser_download_url"]}|{a["size"]}'
            if key not in cache:
                try:
                    with tempfile.NamedTemporaryFile(suffix=".mp3") as f:
                        f.write(http(url, binary=True)); f.flush()
                        cache[key] = probe(f.name)
                except Exception as e:
                    print("skip", a["name"], e); continue
            tracks.append({"title": nice_title(a["name"]), "url": url, "duration": cache[key], "order": a["name"]})
    tracks.sort(key=lambda t: t["order"])
    for t in tracks: t.pop("order")
    (GEN / "library.json").write_text(json.dumps(tracks, indent=1), encoding="utf-8")
    print(f"::notice::library: {len(tracks)} tracks")


async def build_announcements(settings):
    voices = [settings.get("announcer_voice", "en-GB-SoniaNeural"), "en-GB-SoniaNeural"]
    out = []
    (GEN / "announcements").mkdir(parents=True, exist_ok=True)
    for a in load("announcements.json"):
        if a.get("enabled") is False: continue
        entry = {"id": a["id"], "enabled": True, "programs": a.get("programs", []), "text": a.get("text", "")}
        if a.get("audio"):
            try: entry.update(url=a["audio"], duration=probe(a["audio"]))
            except Exception as e: print("announcement audio failed", a["id"], e); continue
        elif a.get("text"):
            h = hashlib.sha1((a["text"] + voices[0]).encode()).hexdigest()[:10]
            rel = f"announcements/{a['id']}-{h}.mp3"
            if await tts(a["text"], voices, GEN / rel):
                entry.update(url="generated/" + rel, duration=probe(GEN / rel))
            else: continue
        else: continue
        out.append(entry)
    (GEN / "announcements.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"::notice::announcements: {len(out)}")


def clean(s, limit):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "."
    return s


async def build_news(settings):
    import feedparser
    feeds = [feedparser.parse(http(u)) for u in settings.get("news_feeds", []) if u]
    want, items, i = settings.get("news_headlines", 6), [], 0
    seen = set()
    while len(items) < want and any(i < len(f.entries) for f in feeds):
        for f in feeds:
            if i < len(f.entries) and len(items) < want:
                e = f.entries[i]; title = clean(e.get("title"), 140)
                if title and title.lower() not in seen:
                    seen.add(title.lower()); items.append((title, clean(e.get("summary"), 200)))
        i += 1
    if not items:
        print("::warning::no news items; skipping bulletin"); return
    tz = ZoneInfo(settings.get("timezone", "UTC"))
    when = (dt.datetime.now(tz) + dt.timedelta(minutes=20)).strftime("%-I %p")
    name = settings.get("station_name", "Kitara Radio")
    parts = [f"This is {name}. Here is your {when} news update."]
    for n, (t, s) in enumerate(items):
        parts.append(f"{t}." + (f" {s}" if s and not s.startswith(t[:30]) else ""))
    parts.append(f"That was the news. Stay with {name}.")
    path = GEN / "news.mp3"
    if await tts("\n\n".join(parts), [settings.get("news_voice", "en-GB-RyanNeural"), "en-GB-RyanNeural"], path):
        (GEN / "news.json").write_text(json.dumps({
            "url": "generated/news.mp3", "duration": probe(path),
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "headlines": [t for t, _ in items]}, indent=1), encoding="utf-8")
        print(f"::notice::news: {len(items)} items")


async def main():
    if SITE.exists(): shutil.rmtree(SITE)
    shutil.copytree(ROOT / "site", SITE)
    shutil.copytree(ROOT / "data", SITE / "data")
    GEN.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}
    settings = load("settings.json")
    build_library(settings, cache)
    CACHE_FILE.write_text(json.dumps(cache))
    for step in (build_announcements, build_news):
        try: await step(settings)
        except Exception as e: print(f"::warning::{step.__name__} failed: {e}")


asyncio.run(main())

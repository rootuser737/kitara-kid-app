"""Ideawood Radio Manager - small Flask app for Render.

Serves the radio manager page behind a password and talks to GitHub with a
server-side token, so the token never reaches the browser.

Environment variables:
  ADMIN_PASSWORD  password for the manager (required)
  GITHUB_TOKEN    fine-grained token: Contents + Actions (+ Pages optional) read/write on the repo
  GITHUB_REPO     e.g. rootuser737/kitara-kid-app
  GITHUB_BRANCH   default main
  SECRET_KEY      random string for session cookies
  SONGS_TAG       release tag for uploaded songs (default: songs)
"""
import base64, functools, hmac, json, os, pathlib, re, time

import requests
from flask import Flask, Response, abort, jsonify, request, session

ROOT = pathlib.Path(__file__).resolve().parents[1]
ADMIN_HTML = ROOT / "radio" / "site" / "admin.html"
REPO = os.environ.get("GITHUB_REPO", "rootuser737/kitara-kid-app").strip()
BRANCH = os.environ.get("GITHUB_BRANCH", "main").strip()
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
PASSWORD = os.environ.get("ADMIN_PASSWORD", "").strip()
SONGS_TAG = os.environ.get("SONGS_TAG", "songs")
KINDS = {"settings": dict, "programs": list, "schedule": dict, "announcements": list}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or "dev-only-change-me"
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=100 * 1024 * 1024)


def gh(method, path, **kw):
    url = path if path.startswith("http") else f"https://api.github.com/repos/{REPO}{path}"
    h = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {TOKEN}", "X-GitHub-Api-Version": "2022-11-28"}
    h.update(kw.pop("headers", {}))
    return requests.request(method, url, headers=h, timeout=60, **kw)


@app.errorhandler(Exception)
def on_error(e):
    code = getattr(e, "code", 500)
    if isinstance(code, int) and code < 500:
        return jsonify(error=getattr(e, "description", str(e))), code
    app.logger.exception("request failed")
    return jsonify(error=f"{type(e).__name__}: {e}"), 500


def auth(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not session.get("ok"):
            abort(401)
        return f(*a, **k)
    return w


@app.get("/")
def index():
    html = ADMIN_HTML.read_text(encoding="utf-8").replace("<script>", "<script>window.RADIO_SERVER=true;</script><script>", 1)
    html = html.replace('href="logo.svg"', 'href="/logo.svg"')
    return Response(html, mimetype="text/html")


@app.get("/logo.svg")
def logo():
    return Response((ROOT / "radio" / "site" / "logo.svg").read_text(), mimetype="image/svg+xml")


@app.get("/healthz")
def health():
    return "ok"


@app.post("/login")
def login():
    time.sleep(0.4)  # slow down guessing
    pw = (request.get_json(silent=True) or {}).get("password", "").strip()
    if PASSWORD and hmac.compare_digest(pw.encode(), PASSWORD.encode()):
        session["ok"] = True
        session.permanent = True
        return jsonify(ok=True)
    abort(401)


@app.get("/api/data/<name>")
@auth
def get_data(name):
    if name not in KINDS: abort(404)
    if not TOKEN: return jsonify(error="GITHUB_TOKEN is not set on Render (Environment tab)"), 500
    r = gh("GET", f"/contents/radio/data/{name}.json", params={"ref": BRANCH})
    if r.status_code in (401, 403): return jsonify(error="GitHub rejected the token (expired or missing permissions): " + r.text[:150]), 502
    if r.status_code == 404: return jsonify(error=f"GitHub cannot find {REPO} / radio/data/{name}.json on branch {BRANCH}. Check GITHUB_REPO and that the token has access to this repo."), 502
    if r.status_code != 200: return jsonify(error=r.text[:200]), 502
    return Response(base64.b64decode(r.json()["content"]), mimetype="application/json")


@app.put("/api/data/<name>")
@auth
def put_data(name):
    if name not in KINDS: abort(404)
    data = request.get_json(silent=True)
    if not isinstance(data, KINDS[name]): abort(400, "wrong shape")
    cur = gh("GET", f"/contents/radio/data/{name}.json", params={"ref": BRANCH})
    body = {"message": f"Radio manager: update {name}", "branch": BRANCH,
            "content": base64.b64encode((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()).decode()}
    if cur.status_code == 200: body["sha"] = cur.json()["sha"]
    r = gh("PUT", f"/contents/radio/data/{name}.json", json=body)
    return Response(r.text, r.status_code, mimetype="application/json")


@app.post("/api/build")
@auth
def build():
    r = gh("POST", "/actions/workflows/radio.yml/dispatches", json={"ref": BRANCH})
    return Response(r.text, r.status_code)


@app.get("/api/status")
@auth
def status():
    r = gh("GET", "/actions/workflows/radio.yml/runs", params={"per_page": 1})
    run = (r.json().get("workflow_runs") or [{}])[0] if r.ok else {}
    owner, name = REPO.split("/")
    return jsonify(status=run.get("status"), conclusion=run.get("conclusion"), site=f"https://{owner}.github.io/{name}/")


@app.post("/api/upload")
@auth
def upload():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".mp3"): abort(400, "mp3 only")
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", f.filename).replace(" ", "_")
    rel = gh("GET", f"/releases/tags/{SONGS_TAG}")
    if rel.status_code == 404:
        rel = gh("POST", "/releases", json={"tag_name": SONGS_TAG, "name": "Songs", "body": "Songs for Ideawood Radio", "target_commitish": BRANCH})
    if not rel.ok: return Response(rel.text, rel.status_code)
    rel = rel.json()
    for a in rel.get("assets", []):  # replace a same-named file
        if a["name"] == name: gh("DELETE", f"/releases/assets/{a['id']}")
    up = gh("POST", f"https://uploads.github.com/repos/{REPO}/releases/{rel['id']}/assets", params={"name": name},
            data=f.stream.read(), headers={"Content-Type": "audio/mpeg"})
    return Response(up.text[:300], up.status_code)

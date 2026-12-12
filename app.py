import os
import re
import shutil
import tempfile
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

import yt_dlp
from flask import Flask, after_this_request, jsonify, request, send_file, send_from_directory

app = Flask(__name__, static_folder="static")

ALLOWED_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com", "mobile.x.com"}
STATUS_RE = re.compile(r"^/[^/]+/status/\d+")
MAX_FILESIZE = 500 * 1024 * 1024  # 500 MB
RATE_LIMIT = 8  # requests per minute per IP

_hits = defaultdict(deque)


def rate_limited(ip):
    now = time.time()
    q = _hits[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


def valid_x_url(raw):
    try:
        u = urlparse(raw.strip())
    except Exception:
        return None
    if u.scheme not in ("http", "https") or u.hostname not in ALLOWED_HOSTS:
        return None
    if not STATUS_RE.match(u.path):
        return None
    return f"https://x.com{u.path}"


@app.get("/")
def index():
    base = os.path.dirname(os.path.abspath(__file__))
    return send_from_directory(base, "index.html")


@app.get("/api/download")
def download():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
    if rate_limited(ip):
        return jsonify(error="Too many requests. Wait a minute and try again."), 429

    url = valid_x_url(request.args.get("url", ""))
    if not url:
        return jsonify(error="That doesn't look like an X post link. Use a link like x.com/user/status/123."), 400

    tmp = tempfile.mkdtemp(prefix="xdl_")

    @after_this_request
    def cleanup(response):
        # Remove the temp folder after the response finishes streaming.
        response.call_on_close(lambda: shutil.rmtree(tmp, ignore_errors=True))
        return response

    opts = {
        "outtmpl": os.path.join(tmp, "%(id)s.%(ext)s"),
        "format": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": MAX_FILESIZE,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as e:
        shutil.rmtree(tmp, ignore_errors=True)
        msg = str(e).lower()
        if "no video" in msg or "no media" in msg:
            return jsonify(error="That post doesn't contain a video."), 404
        if "protected" in msg or "private" in msg or "login" in msg or "age" in msg:
            return jsonify(error="That post is private, age-restricted, or needs a login."), 403
        return jsonify(error="Couldn't download that video. Check the link and try again."), 502

    files = [f for f in os.listdir(tmp) if f.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))]
    if not files:
        shutil.rmtree(tmp, ignore_errors=True)
        return jsonify(error="No video found in that post."), 404

    path = os.path.join(tmp, files[0])
    return send_file(path, mimetype="video/mp4", as_attachment=True, download_name="x-video.mp4")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

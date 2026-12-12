# X video downloader

Paste an X post link, get the video. Works in iPhone Safari.

## Run locally
    pip install -r requirements.txt   # also install ffmpeg (brew install ffmpeg)
    python app.py
Open http://localhost:8080

## Deploy (Render / Railway / Fly.io)
Create a new web service from this folder. It uses the included Dockerfile (ffmpeg included).
Once live, open the URL on your iPhone. Tap Share > Add to Home Screen for an app-like icon.

## Notes
- Keep yt-dlp current: rebuild/redeploy occasionally (`pip install -U yt-dlp`), since X changes often.
- Only download videos you have the right to save.
- Limits: 500 MB per video, 8 requests per minute per IP (edit in app.py).

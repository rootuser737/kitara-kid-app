# Ideawood Radio: automated 24/7 FM-style radio on GitHub

The schedule, songs, news and announcements live in this repo. GitHub Actions rebuilds the station every hour and
GitHub Pages serves the player. Every listener's browser works out what is on air from the clock, so everyone hears the
same thing at the same time with no streaming server.

- Download page for listeners (no GitHub account needed): `https://rootuser737.github.io/kitara-kid-app/download.html`
- Player: `https://rootuser737.github.io/kitara-kid-app/` (tries to start automatically; tap anywhere if the browser blocks sound)
- Manager (Render): see below. A token-in-browser manager is also available at `/admin.html` on the Pages site.

## Management web app on Render
1. Render dashboard → **New → Blueprint** → pick `rootuser737/kitara-kid-app` (it reads `render.yaml`).
2. Fill in the two secret values:
   - `ADMIN_PASSWORD`: the password you will log in with.
   - `GITHUB_TOKEN`: fine-grained token for this repo with **Contents: read/write** and **Actions: read/write**.
     Uploading songs also needs **Releases/Contents write**, which Contents covers.
3. Open the Render URL, log in, and manage: schedule, programs, announcements, station settings (name, FM frequency, news
   feeds, voices) and **Upload songs**. Every save commits to GitHub and rebuilds the station.

Free Render instances sleep when idle, so the first page load can take about 30 seconds. The radio itself is unaffected.

## One-time GitHub setup
1. Settings → Pages → Source: **GitHub Actions**.
2. Songs: upload MP3s from the manager (stored in the `songs` release) or point `library_sources` at another release.
3. Run **Radio build & deploy** once from the Actions tab.

## What runs automatically
| What | How |
|---|---|
| Hourly news (RSS to speech) | workflow at :40, plays at the top of each hour |
| Announcements (text to speech) | rebuilt whenever you save in the manager |
| New songs | picked up from the release on the next build |

## Notes
- Scheduled workflows can be a few minutes late and pause after 60 days with no repo activity.
- Only broadcast music you have the rights to.
- For a true Icecast/Shoutcast stream (TuneIn, car radios) run Liquidsoap on a server reading the same JSON.

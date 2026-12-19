# Kitara Radio — automated 24/7 radio on GitHub

A "virtual live" station: the schedule, songs, news and announcements all live in this repo, GitHub Actions
rebuilds the station every hour, and GitHub Pages serves it. Every listener's browser works out what is on air
from the clock, so everyone hears the same thing at the same time, with no streaming server to pay for or keep alive.

## One-time setup (in the rootuser737 repo)
1. **Settings → Pages → Source: GitHub Actions.**
2. **Songs**: put your MP3s in a Release of this repo (e.g. tag `kitara-kid-all-songs`) and set `library_sources`
   in the Radio Manager to `rootuser737/kitara-kid-app@kitara-kid-all-songs`. (Releases do not copy with a git push.)
3. **Actions tab → "Radio build & deploy" → Run workflow.** After ~2 minutes the station is live at
   `https://rootuser737.github.io/kitara-kid-app/` and the manager at `.../admin.html`.
4. **Manager login**: create a fine-grained token (rootuser737 → Settings → Developer settings) limited to this repo with
   *Contents: read/write* and *Actions: read/write*, then paste it in the manager.

## What runs automatically
| What | How |
|---|---|
| Hourly news (RSS → speech) | workflow at :40, plays at the top of each hour |
| Announcements (text → speech) | rebuilt whenever you save in the manager |
| New songs | picked up from the release on the next build |
| Schedule / programs | `radio/data/*.json`, edited from the web manager |

## Notes
- Scheduled workflows can be delayed a few minutes by GitHub and are paused after 60 days with no repo activity (any commit re-enables them).
- Keep Pages sites to music you have rights to broadcast.
- For a real Icecast/Shoutcast stream (TuneIn, car radios), run Liquidsoap on a small server reading the same JSON; the data format is already there.

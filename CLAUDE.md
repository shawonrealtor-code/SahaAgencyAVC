# Saha AVC — project memory for Claude Code

Handoff from the Claude.ai project chat (Oct–Dec 2026). Read this first; it holds everything decided so far.

## What this is
AI Virtual Concierge (AVC) for **Saha Agency** (Saha Insurance Agency, Woodbridge, VA; site sahaagency.com).
A life-size video receptionist on a reception screen (and any browser). Visitor taps the mic or types a
question; the AVC plays a premade video of a real-looking presenter (woman in a black floral saree, made in
Google Flow) or speaks a live AI answer over a talking loop.

Owner/builder: KHAN (MD Shawon Arif Khan). GitHub: `shawonrealtor-code/SahaAgencyAVC` (branch `main`).

### Hard rules from the owner
- The concierge says **"I'm your AVC"**. It has **no personal name**. "Nefa/Nafa/Nifa" are ignored in matching.
- Everything runs **locally** on the office PC (no cloud AI fees).
- Keep answers short and spoken-style.
- ngrok token was exposed in chat once; owner said that's fine.

## Architecture
```
Visitor -> Screen (Vite vanilla JS, Chrome kiosk)  -> Backend FastAPI (Docker saha-avc-api, host 127.0.0.1:8081 -> container 8080)
                                                        -> Ollama qwen3:8b (host.docker.internal:11434)
                                                        -> Kokoro TTS :8880 voice af_heart (kokoro-fastapi image)
                                                        -> copy of sahaagency.com (refreshed every 6 h)
Phones/laptops -> avc.sahaagency.com (Hostinger auto-deploys repo; securepayllc.com being retired) -> backend via api.sahaagency.com (Cloudflare named tunnel, Windows service; CLOUDFLARE-SETUP.ps1), ngrok static domain as backup
```
- ngrok account: mysecuresoftware1 (Gmail mysecuresoftware1@gmail.com), static domain
  `retorted-sprite-sprinkler.ngrok-free.dev` -> localhost:8081. Written in `avatar-frontend/public/backend.json`.
- Old ngrok account had a stale cloud endpoint hijacking its domain -> that's why we moved accounts.
- `TUNNEL.ps1` = Cloudflare quick tunnel backup (passes `--config` with an empty file because a broken
  `~/.cloudflared/config.yml` made it fail).

## Answer pipeline (`backend/app/main.py` `/api/ask`)
1. `library.quick_match` exact match -> premade video (source `library`).
2. `faq.find` TF-IDF over all prepared questions (`backend/app/faq.py`):
   - score >= **0.62 STRONG** -> instant answer
   - 0.28–0.62 **MAYBE** -> Qwen picks one of top 4 or "none" (JSON, 12 tokens)
   - < 0.28 -> live
   - synonyms, kept phrases, suffix trimming, topic penalties (0.8 per missing topic, 0.9 per extra topic),
     AVC mishearings abc/avg/avs -> avc. Reloads when data files change (mtime).
3. Live Qwen answer with `data/insurance_system_prompt.txt` + `insurance_knowledge.json` + website text (source `live`).
- FAQ answers that have a `video` reuse the library clip. Others are spoken with Kokoro.
- TTS disk cache `/app/cache/tts`, pre-warmed in background at startup for every prepared answer.

## Frontend (`avatar-frontend/`)
- `src/components/VideoConcierge.js`: two `<video>` layers crossfading (380 ms; 140 ms between clips).
  Background clips idle_loop / listening / thinking / talking_base preloaded as blobs (listening/thinking optional).
  Library clips preloaded one by one in background. After a premade answer -> back to idle.
  iOS: `unlockSound()` on first tap.
- `src/services/api.js`: backend candidates in order `?api=` -> `backend.json` -> saved address -> default; uses
  first that passes `/health`. Sends `ngrok-skip-browser-warning` header. (Fixed a bug where a stale `?api=`
  saved in localStorage stuck devices on a dead address.)
- Layout: landscape = two columns (presenter left, card right); portrait = card at bottom; container queries
  for narrow panels. Card shows: Saha Agency logo, "Virtual Concierge", suggested-question chips, mic button,
  keyboard + reset buttons, footer (703) 627-0444 · 14484 General Washington Dr, Woodbridge, VA 22193 · Mon–Fri.
- `vite.config.js` proxies `/api` and `/health` to 8081. Dev URL http://localhost:5173.

## Content
- `data/answer_library.json`: **53 answers** = 29 agency video answers + 24 AVC answers.
  AVC answers are split into **84 clips** `avc_<id>_<n>.mp4` under `public/videos/library/` (answers were
  rephrased so splits fall at sentence ends).
- `data/faq.json`: **124 answers / 1,240 phrasings** (100 insurance topics x 10 + extras), built by
  `tools/build_faq.py` from `tools/faq_source_1/2/3.py`.
- AVC presentation knowledge (24 Q&A) came from `AI_VIRTUAL_CONCIERGE_AVC_Presentation.docx` (in `handoff/docs`).
- Tests: `test_faq_match.py` 93/98, `test_presentation.py` 29/29.

## Video production (Google Flow)
- Start every clip from `saha-start-frame.png`, 9:16, 1080p.
- Prompts: `FLOW_PROMPTS.txt` (agency + background loops), `FLOW_PROMPTS_AVC.txt` (84 AVC clips),
  also `Saha_AVC_Flow_Prompts.docx`.
- `tools/prepare_clips.py` trims silence + normalizes loudness; `tools/build_avc_videos.py` maps AVC clips.
- Background clips: idle_loop, listening, thinking, talking_base (in `public/videos/`).

## Scripts (Windows PowerShell, run from `C:\Saha AVC`)
INSTALL (one time) · START (daily) · UPDATE (downloads GitHub zip, robocopy, rebuild) · ONLINE (ngrok) ·
TUNNEL (cloudflare backup) · AUTOSTART-ON/OFF · AUTORUN (watchdog + Chrome kiosk) · voice-samples.ps1.
After every push: run UPDATE.ps1 on the office PC. Website updates itself via Hostinger.

## Hardware plans (for the reception screen, Virginia USA prices, approx.)
| Plan | Setup | Cost |
|---|---|---|
| Cheapest | 55" TV + wireless clicker/mic, existing old PC running Chrome | $400–550 |
| Recommended | Samsung QM55C (portrait OK) + IR touch frame + USB mic | $1,100–1,500 |
| Premium | Samsung QM65C on floor stand + touch frame + mic array | $1,650–2,600 |
Doc: https://claude.ai/artifact/3TdhfjuLaDDaTSZCBx3zGw

## Docs made in Claude.ai
- Complete Software Documentation (diagrams, chart, screenshots): https://claude.ai/artifact/6jzkayhcZHoggFJjieELYK
- AVC Screen Setup — 3 Plans: https://claude.ai/artifact/3TdhfjuLaDDaTSZCBx3zGw

## History of fixes (don't reintroduce)
- Stale `?api=` in localStorage -> health-checked candidate list.
- ngrok domain hijacked by old cloud endpoint -> new ngrok account.
- cloudflared bad config -> `--config` empty file.
- UI overlap in narrow panel -> container queries.
- Clips splitting mid-sentence -> rephrased answers.

## Startup reliability (Dec 23)
- START.ps1 waits for each part (Docker 180 s, Ollama 90 s, Kokoro 90 s, backend /health 120 s, Vite 90 s),
  starting Docker Desktop / Ollama / the Kokoro container itself, and skips Vite if autostart already runs it.
- Screen: if background videos fail to load it reloads after 20 s; while the backend is offline it checks every
  10 s (30 s when online) and re-preloads answer videos when the backend comes back.
- Logo: public/saha-logo.png (emblem crop for the round badge), public/saha-logo-full.png (full logo).

## Offline mode (Dec 26)
- When the backend is unreachable the screen still answers: `avatar-frontend/public/offline.json` (built by
  `tools/build_offline.py`) holds all prepared answers + the matcher's word lists; `src/services/offline.js`
  is a line-for-line JS port of faq.py (verified identical scores), threshold 0.45, plus exact-match.
  Video answers play their clips; FAQ answers use the browser's speechSynthesis voice; no match -> "call (703) 627-0444".
  The status stays "Tap to speak" (no red offline badge); header dot turns amber.
- Rebuild order now: edit sources -> build_avc_videos.py (if AVC changed) -> build_faq.py -> build_offline.py -> tests -> push.

## Question log + answer cache (Dec 26)
- Backend `app/questions.py`: every /api/ask is logged to `cache/questions/questions.jsonl` (ts, q, source, how,
  score, ms, id, origin). Live AI answers are saved in `cache/questions/answers.json` (60 days) and reused:
  source `cached`. Offline questions arrive via `POST /api/questions/offline` (screen keeps them in localStorage
  `saha-offline-questions` and sends them when /health is OK); unanswered ones get AI answers in the background.
- `tools/question_report.py` -> `reports/questions-<date>.md` (ranked unknown questions, AI answer, Google Flow
  prompt for the top 10) + `data/faq_candidates.json`. `tools/promote_questions.py <id>...` -> `data/faq_learned.json`
  (backend loads it with faq.json) and rebuilds offline.json. reports/ and faq_candidates.json are gitignored
  (visitor privacy); UPDATE.ps1 never overwrites faq_learned.json / faq_candidates.json / reports.
- No public endpoint exposes visitors' questions.

## Live setup (Dec 26)
- sahaagency.com DNS moved to Cloudflare (nameservers izabella/miles.ns.cloudflare.com, account shawonrealtor@gmail.com); all records DNS only, site still on Hostinger.
- avc.sahaagency.com = parked domain on the Hostinger web app "securepayllc.com" (Vite, root avatar-frontend, auto-deploys from GitHub). securepayllc.com/ 301-redirects to avc.sahaagency.com.
- api.sahaagency.com = Cloudflare named tunnel saha-avc (id 330d1fe8-d30d-4a4b-a95d-21e58d7b8ddb) -> 127.0.0.1:8081. Config C:\ProgramData\SahaAVC\cloudflared\config.yml on office PC.
- Office PC project folder is C:\Saha_AVC_3.1\Saha AVC 3.1. The cloudflared Windows service got stuck in StopPending; tunnel currently runs as a minimized cloudflared window (don't close it). After a reboot the service should start with the new config.
- Remote Desktop typing drops Shift (no : _ * capitals); use Tab completion and cd \ when typing commands remotely.

## Open / next
- Office PC must run `UPDATE.ps1` to get latest.
- Make the 87 Flow clips in CLIP_CHECKLIST.md (84 AVC + greeting/who_are_you re-records + not_sure, prompts in
  REDO_PROMPTS.txt). After the re-records arrive, change greeting/who_are_you text to "I'm your AVC" in answer_library.json.
- Measure answer times with tools/measure_timings.py on the office PC.
- Timing chart in the doc is missing: needs real measured answer times from the office PC.
- Pick and buy the screen hardware.

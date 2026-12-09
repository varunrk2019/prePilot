# PrepPilot on your phone (Samsung S24 Ultra)

The phone app is a web app served by the same server that runs on your Mac. It has study cards, voice
practice, résumé prep, mock-interview scoring and history. It does **not** listen to live interviews.

## 1. Start the server on your Mac

Same Wi-Fi (phone and Mac), or USB (below). From `~/Projects/prePilot/backend`:

```bash
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8787
```

`--host 0.0.0.0` lets your phone reach it. The API still needs your token (`APP_SECRET` in `.env`), but
anyone on the same Wi-Fi can reach the server, so use only a network you trust and stop it when done.

## 2. Open it on the phone, with a working microphone

Chrome only allows the microphone on "secure" pages. Pick ONE way:

**A. USB cable (most private, recommended).** On the phone turn on Developer options (Settings, About
phone, Software information, tap Build number 7 times) and USB debugging. On the Mac:

```bash
brew install android-platform-tools
adb reverse tcp:8787 tcp:8787
```

Then open `http://localhost:8787/m/` in Chrome on the phone. Run `adb reverse` again if you replug.

**B. Wi-Fi + one Chrome setting.** Find the Mac's address (`bash scripts/phone_help.sh` prints it). In
Chrome on the phone open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`, add
`http://<mac-address>:8787`, set it to Enabled, relaunch Chrome, then open `http://<mac-address>:8787/m/`.

**C. A secure tunnel.** `brew install cloudflared` then `cloudflared tunnel --url http://localhost:8787`
gives an `https://` address that works anywhere. It exposes your server to the internet (the API still
needs the token), so stop it when you finish.

Study cards, typed practice and résumé prep work without the microphone; only voice practice needs a secure page.

## 3. First run

1. Open **Settings**, paste the token: `grep '^APP_SECRET=' ~/Projects/prePilot/.env | cut -d= -f2- | pbcopy` on the Mac copies it (send it to the phone through a private channel).
2. Tap **Save and test connection**. Upload your résumé and fill in the role, company and job description.
3. Chrome menu, **Add to Home screen**, to install it like an app.
4. Allow the microphone when Chrome asks (first time you press Start answering).

## What each tab does

- **Study:** common questions by topic (AI, Java, databases, system design, low-level design, algorithms, behavioral). Tap one for an answer in your own voice, built from your résumé. Read aloud, mark as known, next/previous.
- **Practice:** a question is read aloud, you answer out loud, it transcribes, scores structure, relevance and clarity, shows pace and filler words, and can show a model answer.
- **Résumé:** predicts follow-up questions for each résumé point and asks for details only you know; your answers are saved and used in every answer.
- **History:** sessions recorded on your Mac.
- **Settings:** token, job details, style, résumé files.

## Notes and limits

- Answers use the AI provider you set on the Mac (`LLM_PROVIDER` in `.env`). Check the free-tier privacy note for Gemini.
- Voice goes to your own server for transcription (Deepgram if configured) and is not stored.
- Keep the screen on while recording (the app asks Chrome to). Samsung battery saving can interrupt background use.
- Answers can still be wrong: read them, and add your real details in the Résumé tab so they match your experience.
- If you change the app files, bump `CACHE` in `sw.js` so phones pick up the update.


## Voice mode (hands-free practice)

In **Practice**, tap **Start voice mode**. The phone reads a question aloud, opens the microphone by itself,
notices when you stop talking (about 2 seconds of quiet), scores your answer, reads out your scores and top tip,
asks one follow-up, then moves on to the next question. A 5-question round ends with a spoken report.
Tap **Stop voice mode** at any time. If it hears nothing twice in a row it stops and lets you type.
It only ever listens to your own answer, after it has finished speaking.

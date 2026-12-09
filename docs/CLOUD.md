# Run PrepPilot without your laptop (cloud server)

The phone app is a web page served by the backend. If the backend runs on a small cloud server instead of
your Mac, the phone works from anywhere, over **https**, so the microphone works with no flags or cables.

**What this is for:** study cards, spoken mock interviews, scoring, résumé prep. The phone app has no
live-interview mode (see `CLAUDE.md`).

## Before you start: keep it private

The server will be reachable from the internet and holds your résumé and your API keys.

- Set `PUBLIC_SERVER=true`. The server then refuses to start unless `APP_SECRET` is 24+ random characters.
- Make the secret with `openssl rand -hex 24`. Never reuse a password.
- Keys (`DEEPGRAM_API_KEY`, `GEMINI_API_KEY` or `ANTHROPIC_API_KEY`) go into the host's **secret / environment
  variable** screen, never into the repo and never into chat.
- Use only `LLM_PROVIDER=gemini` or `anthropic` in the cloud. `claude_cli` needs your Claude login on the same
  machine, so it only works on your Mac.
- Free Gemini lets Google use prompts to improve its products. Do not put anything confidential in practice
  answers or in the résumé you upload if that bothers you.

## Option 1: Fly.io (small, always-on, keeps your data)

1. Install and sign in: `brew install flyctl && fly auth login`.
2. From the repo's `backend/` folder: `fly launch --no-deploy` (accept the Dockerfile, pick a nearby region,
   internal port `8787`).
3. Create a 1 GB volume so your résumé and history survive restarts, then mount it at `/data`:
   `fly volumes create data --size 1`, and in `fly.toml` add
   ```toml
   [mounts]
     source = "data"
     destination = "/data"
   ```
4. Set the settings (you will be asked to paste each secret value into the terminal; nothing is echoed):
   ```bash
   fly secrets set APP_SECRET="$(openssl rand -hex 24)" PUBLIC_SERVER=true \
     DATABASE_URL=sqlite:////data/preppilot.db STT_PROVIDER=deepgram LLM_PROVIDER=gemini
   fly secrets set DEEPGRAM_API_KEY=... GEMINI_API_KEY=...
   ```
   Read `APP_SECRET` back with `fly ssh console -C "printenv APP_SECRET"`; you paste it into the phone's Settings tab.
5. `fly deploy`, then open `https://<your-app>.fly.dev/m/` on the phone and choose **Add to Home screen**.

## Option 2: Render or Railway (click-through)

Create a **Web Service** from the GitHub repo with root directory `backend`, the Dockerfile build, port `8787`,
and the same environment variables as above. Add a persistent disk mounted at `/data` and set
`DATABASE_URL=sqlite:////data/preppilot.db`. Without a disk, your résumé is lost on every redeploy.

## Option 3: A tunnel from the Mac (not a cloud server)

If the Mac is on but you are not next to it: `cloudflared tunnel --url http://localhost:8787` and open the
https link it prints. This stops working when the Mac sleeps.

## First run on the phone

1. Open `https://<your-host>/m/`, go to **Settings**, paste `APP_SECRET`.
2. **Résumé** tab: upload your résumé again (the cloud server has its own database).
3. **Practice** tab: choose a 5- or 10-question round.

## Costs and limits

Deepgram and Gemini have free tiers with limits; a small Fly machine is a few dollars a month. Set a spending
cap in each provider's dashboard.

## Not verified

I could not deploy to a real host from this environment. The Dockerfile builds the same app that passes the
tests, and the secret check is tested, but the host steps above have not been run end to end.

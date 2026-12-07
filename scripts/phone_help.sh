#!/usr/bin/env bash
# Prints the addresses to use on your phone. Run on the Mac:  bash scripts/phone_help.sh
ip=""
for dev in en0 en1 en2; do
  ip="$(ipconfig getifaddr "$dev" 2>/dev/null || true)"
  [ -n "$ip" ] && break
done
[ -z "$ip" ] && ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
cat <<MSG
PrepPilot on your phone

1) Start the server so the phone can reach it:
     cd backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8787

2) Same Wi-Fi:  http://${ip:-<your-mac-address>}:8787/m/
   (voice practice also needs the Chrome flag, see docs/PHONE.md, option B)

3) USB (best for the microphone):
     brew install android-platform-tools
     adb reverse tcp:8787 tcp:8787
   then open  http://localhost:8787/m/  in Chrome on the phone.

Token for Settings: grep '^APP_SECRET=' .env | cut -d= -f2- | pbcopy   (copies it, nothing is printed)
MSG

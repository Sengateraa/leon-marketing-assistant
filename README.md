# Leon: your design and marketing assistant

One server holds Leon's brain and memory. Your laptop and both phones are windows into it, so they all share the same conversations, memory and files. This version is focused on graphic design, digital marketing, AI for marketing, and marketing management. The workspace includes a starter marketing playbook.

## What works in this draft
- Chat with Claude as the brain, with long-term memory (SQLite) and conversation history shared across devices
- Live web research (Anthropic's hosted web search) and reading full web pages
- Reads files you put in `workspace/`: PDF, Word, Excel, PowerPoint, text, CSV
- Creates Word, Excel and PowerPoint files, plus images (needs an OpenAI key)
- Installable app on phones and PC, with voice input and optional spoken replies
- Website widget: add Leon to sites you design with one script tag
- Not connected yet: video generation (stub ready in `server/tools.py`)

## 1. Set up on your laptop (about 10 minutes)
```
cd leon
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # Mac/Linux: cp .env.example .env
```
Open `.env` and fill in `ANTHROPIC_API_KEY` (from console.anthropic.com) and a long random `LEON_TOKEN`.

Start it:
```
uvicorn server.main:app --host 0.0.0.0 --port 8000
```
Open http://localhost:8000, enter your token in Settings, and say hello.

## 2. Use it on your phones
**Same Wi-Fi:** find your laptop's local IP (`ipconfig`), then open `http://THAT-IP:8000` on the phone and enter it as the server address in Settings.

**From anywhere (recommended):** install Tailscale (free) on the laptop and both phones. Your laptop gets a private address that works from any network, and `tailscale serve` can give it HTTPS. HTTPS matters: phones only allow the microphone, and "install as app", on secure pages.

Install as an app: Android Chrome, menu, "Install app". iPhone Safari, Share, "Add to Home Screen".

The laptop must be on for Leon to answer. Later you can move the same folder to a small cloud server so it's always on.

## 3. Put Leon on your websites
Set `LEON_SITE_KEY`, `LEON_ALLOWED_ORIGINS` (your site's address) and `LEON_SITE_PERSONA` in `.env`, then add this to the site:
```
<script src="https://YOUR-LEON-SERVER/embed.js"
        data-server="https://YOUR-LEON-SERVER" data-key="YOUR_LEON_SITE_KEY" data-title="Ask me"></script>
```
The website version can only search the web. It cannot see your files or memory. The server must be reachable over HTTPS from the public internet for this.

## Safety notes
- Leon's file tools are restricted to `workspace/`. Do not put secrets in files you ask it to read.
- Anyone with your `LEON_TOKEN` can use the private assistant and its tools. The web app stores this token in that device's browser storage; use a device you control and revoke/rotate the token if it is lost.
- Use HTTPS whenever traffic leaves your own machine. The app is designed for a trusted personal server, not as a hardened public multi-user service; put it behind a VPN or an authenticated reverse proxy.
- Uploads are limited to 25 MB. URL reading accepts public HTTP/HTTPS addresses and rejects local/private destinations, but keep the server patched and avoid granting it access to sensitive network services.
- `LEON_SITE_KEY` appears in the website widget's JavaScript and is public. It only deters casual misuse; origin checks and CORS do not authenticate callers outside a browser. Expect that endpoint to be callable by third parties and monitor provider usage. Do not enable it unless that tradeoff is acceptable.
- Your messages and file contents are sent to Anthropic's API when Leon works on them.

## Next steps (in this order)
1. Use it for a week and note what it gets wrong.
2. Calendar and email connections (Google Calendar API), then a morning briefing.
3. Video and better image providers.
4. Scheduled tasks and reminders so Leon acts without being asked.
5. Real streaming replies and a document search index for large course folders.

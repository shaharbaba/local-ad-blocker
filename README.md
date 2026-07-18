# local-ad-blocker

Blocks ads — but **only** on the devices you personally choose. Every other
device on your Wi-Fi keeps working exactly as before; nothing is forced on
anyone.

## How to run it — 4 steps

### 1. Install

On the computer that will act as the server:

```bash
cd local-ad-blocker
pip install -r requirements.txt
```

### 2. Start the server

```bash
sudo python3 run.py
```

It needs `sudo` because it listens on port 53, the standard DNS port —
that's what lets phones and computers use it. Leave this window open; the
server only blocks ads while it's running.

### 3. Find this computer's address

Open a **new** terminal window (on the same computer) and run:

```bash
hostname -I               # Linux
ipconfig getifaddr en0    # Mac (Wi-Fi)
```

You'll get something like `192.168.1.50`. Write it down — every device you
protect in step 4 needs this address.

### 4. Turn on ad-blocking for a device

This is a normal Wi-Fi setting, nothing to install on the device itself. Go
to that device's Wi-Fi settings and set its **DNS server** to the address
from step 3:

| Device | Where |
|---|---|
| iPhone | Settings → Wi-Fi → (ⓘ) next to your network → Configure DNS → Manual → Add Server |
| Android | Wi-Fi → tap your network → Advanced → IP settings: Static → DNS 1. Also set **Private DNS to Off** (Settings → Network & internet → Private DNS) |
| Windows | Network adapter Properties → Internet Protocol Version 4 (TCP/IPv4) → Use the following DNS server |
| Mac | System Settings → Wi-Fi → Details → DNS |

Give it a minute — ads should start disappearing on that device.

**To turn it off again:** go back to the same setting and switch it back to
"Automatic" / remove the manual DNS entry. That's it.

## Good to know

- Only devices you manually set up this way are affected — anyone else on
  the Wi-Fi is completely untouched.
- A device using a VPN or "Secure/Private DNS" won't be affected unless you
  turn that off too (see the Android note above).
- In mobile games, a "watch an ad for a reward" button may hang instead of
  just skipping the ad — the game is still waiting for an ad that will
  never arrive. That's an expected side effect, not a bug.
- **Windows only:** Windows Firewall blocks other devices from reaching
  your server by default. The Windows setup below opens the needed rule
  automatically; if you start it manually instead, you'll need to allow
  inbound UDP port 53 yourself.

## Leaving it running unattended (recommended for a desktop with no monitor)

Just leaving a terminal window open isn't reliable — it stops on reboot, on
Windows Update restarts, or if the process ever crashes. Set this up once
and it takes care of itself.

**Windows:**
1. Open PowerShell **as Administrator**.
2. From inside the `local-ad-blocker` folder, run:
   ```powershell
   powershell -ExecutionPolicy Bypass -File deploy\windows\install_windows_task.ps1
   ```

This registers a Scheduled Task that starts the server at boot — even with
nobody logged in and the monitor disconnected — opens the firewall so other
devices can reach it, and **automatically restarts it (up to 999 times) if
it ever crashes.**

**Linux:** see "Run it automatically" below.

### How do I know it's actually still running?

Run this anytime, from a terminal on the server machine:
```bash
python3 scripts/check_status.py
```
It sends the server a real DNS query and prints `STATUS: RUNNING` or
`STATUS: NOT WORKING` — this checks that ad-blocking is actually working,
not just that some process happens to be alive.

A few other ways to check, especially useful after you've disconnected the
monitor and can only check remotely (e.g. via Remote Desktop):
- **Windows:** `Get-ScheduledTask -TaskName LocalAdBlocker | Get-ScheduledTaskInfo`
  — `LastTaskResult: 0` means it's healthy; a non-zero value means it
  crashed (Task Scheduler will already have restarted it automatically).
- The log file `ad_blocker.log` (created next to `run.py`) records every
  blocked/allowed query and any crash, with timestamps — check it even
  when nothing was watching at the time.

## Get a Telegram message if it crashes, and fix it from your phone

Both parts below are optional and off by default (nothing changes until you
create `telegram_config.json`). The bot only understands four fixed
commands — `/status`, `/restart`, `/logs`, `/help` — and only ever replies
to the one Telegram chat you configure. It cannot run arbitrary commands;
that's intentional, so a leaked bot token or Telegram account can't be used
to take over the computer.

### 1. Create a Telegram bot and find your chat id

1. In Telegram, message **@BotFather** → `/newbot` → follow the prompts.
   You'll get a **bot token** that looks like `123456789:AA...`.
2. Message your new bot anything (e.g. "hi") so it has a chat to reply to.
3. Message **@userinfobot** to get your numeric **chat id** (or open
   `https://api.telegram.org/bot<your token>/getUpdates` in a browser after
   step 2 and look for `"chat":{"id":...}`).

### 2. Configure it

```bash
cp telegram_config.example.json telegram_config.json
```
Edit `telegram_config.json` and fill in your `bot_token` and `chat_id`.
This file holds a secret — it's already in `.gitignore`, never commit it.

### 3. Crash alerts

Nothing extra to do — `run.py` automatically looks for `telegram_config.json`
and, if present, texts you when the server fails to start or crashes
unexpectedly (max one message per 5 minutes, so a crash loop can't flood
your phone).

### 4. Control it from Telegram (`/status`, `/restart`, `/logs`)

Run the bot alongside the server:
```bash
python3 scripts/telegram_bot.py
```
To have it survive reboots and restart itself too:
- **Windows:** `powershell -ExecutionPolicy Bypass -File deploy\windows\install_windows_telegram_bot_task.ps1` (Administrator PowerShell)
- **Linux:** copy `deploy/ad-blocker-telegram-bot.service` the same way as the main service (see below), then `sudo systemctl enable --now ad-blocker-telegram-bot`

Message your bot on Telegram:
- `/status` — runs the same real check as `check_status.py`
- `/restart` — restarts the ad-blocker service (Windows Scheduled Task / systemd, whichever this machine uses)
- `/logs 30` — last 30 lines of `ad_blocker.log` (default 20, max 200)
- `/help` — lists the commands

Messages from any other chat id are silently ignored.

---

<details>
<summary><b>Run it automatically, even after a reboot (Linux)</b></summary>

```bash
sudo mkdir -p /opt/local-ad-blocker
sudo cp -r . /opt/local-ad-blocker
sudo cp deploy/ad-blocker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ad-blocker
```

Now you don't need to keep a terminal window open — it starts on boot and
restarts itself if it crashes (`Restart=on-failure` in the unit file).
Check on it with `systemctl status ad-blocker` or `python3 scripts/check_status.py`.
</details>

<details>
<summary><b>Block more ads (expand the blocklist)</b></summary>

Ships with a curated list of ~120 common ad/tracker domains
(`blocklists/default_blocklist.txt`). To merge in a much larger public list
(run this on the server machine; it needs internet access and is never run
automatically):

```bash
python3 scripts/update_blocklist.py
```
</details>

<details>
<summary><b>How it actually works, technically</b></summary>

The server answers DNS queries. For known ad/tracker domains it returns
`NXDOMAIN` (so the ad never loads); for everything else it forwards the
query untouched to a real upstream resolver (Cloudflare's `1.1.1.1` by
default) and relays the answer back.

It only ever sees traffic from devices manually pointed at it — there's no
captive portal, no DHCP takeover, and no interception of anyone else's
traffic. A device that's never configured to use it never sends it a single
packet.

Testing without `sudo`: run on an unprivileged port instead —
`python3 run.py --host 0.0.0.0 --port 5353` — and query it directly with a
DNS client. (Phones/computers can't be pointed at a custom port through
their normal Wi-Fi settings, so this is for local testing only, not real
devices.)
</details>

<details>
<summary><b>Run the tests</b></summary>

```bash
pip install -r requirements.txt pytest
python3 -m pytest -v
```

41 tests cover domain/subdomain matching, blocklist file loading, a full
end-to-end DNS round trip (blocked domains → NXDOMAIN, allowed domains →
forwarded to a fake upstream resolver), the health check, log tailing,
service-restart command construction, and Telegram bot command parsing +
chat-id authorization. None of it needs internet access or a real Telegram
bot — network calls are faked/mocked.
</details>

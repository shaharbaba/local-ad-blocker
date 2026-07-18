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
restarts itself if it crashes.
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

11 tests cover domain/subdomain matching, blocklist file loading, and a
full end-to-end DNS round trip (blocked domains → NXDOMAIN, allowed domains
→ forwarded to a fake upstream resolver, so tests don't need internet
access).
</details>

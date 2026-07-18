# local-ad-blocker

A small, local **opt-in** DNS ad-blocker for your home network — Pi-hole style,
but deliberately minimal.

**How it works:** the server answers DNS queries. For known ad/tracker
domains it returns `NXDOMAIN` (so the ad never loads); for everything else it
forwards the query to a real upstream resolver (Cloudflare's `1.1.1.1` by
default) and relays the answer back unchanged.

**Opt-in, not network-wide:** the server only ever sees traffic from devices
that have been *manually configured* to use it as their DNS server. There is
no captive portal, no DHCP takeover, and no interception of other devices'
traffic — a device you never configure never sends this server a single
packet and is completely unaffected. To stop using it, just change the
device's DNS setting back.

## Requirements

- Python 3.9+
- `pip install -r requirements.txt`

## Run it

```bash
cd local-ad-blocker
pip install -r requirements.txt

# Quick test on an unprivileged port (no sudo needed):
python3 run.py --host 0.0.0.0 --port 5353

# Real use, listening on the standard DNS port 53 (needs root/CAP_NET_BIND_SERVICE):
sudo python3 run.py --host 0.0.0.0 --port 53
```

Find the LAN IP of the machine running it (needed for the next step):

```bash
hostname -I        # Linux
ipconfig getifaddr en0   # macOS (Wi-Fi)
```

### Run it permanently (Linux, systemd)

```bash
sudo mkdir -p /opt/local-ad-blocker
sudo cp -r . /opt/local-ad-blocker
sudo cp deploy/ad-blocker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ad-blocker
```

## Opt a device in (per device, manual — this is the whole point)

Point that device's **DNS server** at the home machine's LAN IP. Nothing
else on the network changes.

- **Windows:** Network adapter → Properties → IPv4 → "Use the following DNS
  server addresses" → enter the server's IP.
- **macOS:** System Settings → Wi-Fi → Details → DNS → add the server's IP.
- **iOS:** Settings → Wi-Fi → (ⓘ) next to your network → Configure DNS →
  Manual → add the server's IP.
- **Android:** Wi-Fi network settings → Advanced → IP settings → Static →
  set DNS 1 to the server's IP.
- **Linux:** set it in your NetworkManager connection's IPv4 DNS field.

Add `1.1.1.1` as a secondary DNS on the device if you want a fallback while
the server is down.

**Known limitation:** this only blocks plain DNS lookups. A device using
DNS-over-HTTPS (e.g. a browser's "secure DNS" setting) or a VPN will bypass
it — that's expected and fine, since it only ever affects the device that
opted in, never anyone else's traffic.

### Mobile games specifically

The default blocklist includes the major mobile ad SDKs (AppLovin, Unity
Ads, ironSource, Vungle, Chartboost, AdMob, Pangle, Mintegral, and more), so
plenty of in-game ads get blocked too. Two mobile-specific things to check:

- **Turn off "Private DNS" / "Secure DNS" on the phone itself**, or it will
  bypass your manually-set DNS server entirely:
  - Android: Settings → Network & internet → Private DNS → set to **Off**
    (not "Automatic" — some devices still opportunistically use encrypted
    DNS in that mode).
  - iOS: make sure no VPN or "Encrypted DNS" configuration profile is
    active for that Wi-Fi network.
- **Rewarded-video ads may hang or show a blank screen instead of just
  disappearing** — the game still waits for an ad slot that will never
  load, since it doesn't know the request was blocked. This is a real
  limitation of DNS-based blocking; a "watch ad for reward" button may need
  to be avoided or the game may need to be re-tried with DNS blocking
  briefly turned off for that one purchase/reward.

## Update the blocklist

Ships with a curated list of ~90 common ad/tracker domains
(`blocklists/default_blocklist.txt`). To pull in a much larger public list
(run this on the machine with internet access; it's never run automatically):

```bash
python3 scripts/update_blocklist.py
```

## Tests

```bash
pip install -r requirements.txt pytest
python3 -m pytest -v
```

11 tests cover domain/subdomain matching, blocklist file loading, and a full
end-to-end DNS round trip (blocked domains → NXDOMAIN, allowed domains →
forwarded to a fake upstream resolver, so tests don't need internet access).

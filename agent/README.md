# NETSORA AI — Local Discovery Agent (MVP)

This is the local-network bridge for the vendor-neutral NETSORA AI dashboard.

## What the current discovery MVP does
- Runs on a computer inside the school network.
- Exposes a loopback-only API at `127.0.0.1:8765`.
- Scans one private IPv4 subnet no larger than `/21` (up to 2,046 usable addresses).
- Uses ICMP ping, the operating system ARP cache, reverse DNS, and conservative TCP service probes.
- Returns IP, hostname, MAC when available, open ports, and a tentative device category. Port 4370 and recognizable DNS/hostnames (for example, ZKTeco or attendance labels) are flagged as *possible* attendance/fingerprint terminal signatures, not confirmed identification. Recognizable NVR/camera hostnames are also treated as hints.

## Important limitations
- Discovery is vendor-neutral, but this MVP is **not yet full vendor identification or device management**.
- Port signatures are clues only; they cannot reliably identify UDM, DrayTek, Cisco, Fortinet, MikroTik, or every server model.
- Accurate vendor/model identification and live telemetry require adapters using SNMPv3 where supported and authenticated manufacturer APIs (UniFi Network API, DrayTek management interfaces, RouterOS API, Cisco APIs/SNMP, FortiOS API, Omada, and others).
- No passwords are stored or accepted by this discovery MVP. It does not change device configurations. `/capabilities` reports the implemented features. SNMPv3 is explicitly marked unavailable until its read-only adapter is implemented; selecting the reserved SNMP profile returns HTTP 501 rather than silently pretending to scan with SNMP.
- The current browser integration talks to `127.0.0.1` on the same computer running this Agent. The Android APK is a WebView shell and does not yet run this Python Agent or securely reach an Agent on another computer. Phone-to-school and remote multi-school access require a separately authenticated, encrypted pairing/tunnel design. Do not bind this Agent to `0.0.0.0` or expose it or router management ports to the public internet.

## Run locally
Python 3.10+ is required. No third-party packages are needed.

```bash
python netsora_agent.py
```

Then, on the **same computer**, open the NETSORA AI GitHub Pages dashboard and choose **اكتشاف الشبكة**. Check the Agent, enter a private subnet you are authorized to scan, such as `192.168.10.0/24`, and start discovery. Results include IP, MAC (when present in the local ARP cache), tentative vendor/type, confidence, evidence, and open ports. Use **إضافة الأجهزة المكتشفة إلى الأصول** to save the current results in that browser's local inventory.

On Windows, allow the local Python process through the local firewall if prompted. The scan is intentionally capped at /21 (2,046 usable addresses). Use only a subnet you are authorized to administer; larger networks are rejected to avoid unexpectedly broad scans.

## Read-only monitoring endpoint (new)

The local Agent exposes `POST /monitor` for a bounded status refresh of already-registered targets. Send JSON `{"ips":["10.29.0.1","10.29.0.2"]}`; it accepts 1–100 unique private IPv4 targets and returns ICMP reachability, check time, and approximate latency. It does not scan ports or discover additional addresses. A device that does not answer ICMP is not necessarily offline because some devices and firewalls block ping.

## Android discovery boundary

The Android native discovery bridge is limited to one private IPv4 `/24` at a time. It rejects public, loopback, link-local, and other non-RFC1918 targets. Android discovery currently provides tentative IP/hostname/service hints only; MAC/OUI and authenticated vendor API data are not available from this native scan.

## Adapter architecture
Every manufacturer integration must normalize into one common inventory model:
- identity: IP, MAC, hostname, vendor, model, serial (when permitted)
- role: router/firewall, switch, server, access point, camera/NVR, printer, endpoint, UPS, attendance device
- health: uptime, CPU, memory, temperature, interfaces, link state, traffic
- events: link changes, resource thresholds, reachability, service health

Read-only access is the default. Any write operation must show the proposed change and require explicit operator approval.


## RouterOS API adapter (new, read-only)

A first native RouterOS API adapter is available in `routeros.py` for RouterOS 6.49 and 7. It uses the RouterOS API sentence protocol over **API-SSL (TCP/8729)**, verifies TLS certificates by default, and permits only an explicit allowlist of `/print` commands for identity, resources, routerboard, interfaces, IP addresses, routes, and services. It does not expose configuration-write, reboot, or account-management commands. Unit tests cover protocol framing, reply parsing, and the read-only command guard.

This adapter is a library component only at this stage: it is not yet exposed through the dashboard or local Agent HTTP API, and no credentials are stored. Configure a dedicated least-privilege RouterOS account and a trusted API-SSL certificate before a controlled local test. Do not enable the plain-text API on an untrusted network or expose API-SSL to the public internet. The next integration step is a short-lived local credential flow and a sanitized dashboard response, followed by tests against both RouterOS 6.49 and 7 hardware.


## Local RouterOS inventory endpoint

The local agent exposes `POST /routeros/inventory`. Send JSON fields `host` (private IPv4 literal), `username`, `password`, and optional `port` (default 8729). The endpoint rejects public IPs, hostnames, loopback, and link-local targets. It connects using verified TLS to RouterOS API-SSL, runs only the read-only allowlisted print commands, and returns a sanitized inventory. Credentials are used only for that request and are not written to disk, logs, browser storage, or the response. Use a dedicated least-privilege RouterOS account and a certificate trusted by the computer running the agent. The endpoint is local-agent functionality only; dashboard credential form and remote access are not implemented yet.

Example request (run only on the computer hosting the agent):

```bash
curl -X POST http://127.0.0.1:8765/routeros/inventory \\
  -H 'Content-Type: application/json' \\
  -d '{"host":"10.29.0.1","username":"netsora-readonly","password":"ENTER_LOCALLY"}'
```

Do not put real credentials in shell history, screenshots, tickets, or source control. Prefer a local secure prompt or the future dashboard credential dialog.


## UniFi Network API adapter (read-only)

`unifi.py` supports inventory reads from UniFi OS consoles such as UDM and UDM Pro. The local Agent exposes `POST /unifi/inventory` with `host` (private IPv4 literal), `username`, `password`, and optional `site` (default: `default`). It uses HTTPS with normal certificate and hostname verification; self-signed/untrusted certificates are rejected rather than silently bypassed. The adapter reads device, client, and health statistics only. It has no configuration-write methods. Credentials and session cookies remain in memory for the request and are not persisted. Use a dedicated UniFi account with read-only permissions where supported.

## SNMPv3 adapter (read-only authPriv)

`snmpv3.py` adds SNMPv3 inventory reads using PySNMP 7. Install the optional dependency from the agent directory:

```bash
python -m pip install -r requirements-snmpv3.txt
```

The local Agent exposes `POST /snmpv3/inventory` with `host` (private IPv4 literal), `username`, `auth_key`, and `priv_key`; optional `auth_protocol` (SHA, SHA256, MD5), `priv_protocol` (AES or DES), and `port` (161) are supported. SNMPv3 authPriv is required. The adapter reads system identity and interface-table OIDs only, with a bounded interface walk; it never sends SNMP SET. Credentials are request-scoped and are not persisted. Configure SNMPv3 on each managed device with a dedicated least-privilege user and restrict SNMP access to the Agent host. UDP/161 must be reachable on the trusted management network.

These adapters are implemented in the local Agent API, but the public dashboard does not yet provide their credential forms. Test from the computer running the Agent, on the same trusted LAN. Do not paste live credentials into GitHub, chat, shell history, or source files. A successful unit test validates local input handling, not authentication against a physical UDM or switch.


## Dashboard connection panels

The GitHub Pages dashboard now includes local credential forms for RouterOS, UniFi OS (UDM/UDM Pro), and SNMPv3. They send requests directly to the loopback Agent at `127.0.0.1:8765`; passwords and SNMP keys are cleared from the form after each attempt and are not written to localStorage. The Agent returns a restricted UniFi field set rather than forwarding arbitrary controller response fields. The browser and Agent must run on the same computer for this local mode. The dashboard does not provide remote multi-site access; that requires the separately designed authenticated outbound relay.

The CI workflow installs the optional PySNMP dependency and checks that the required PySNMP 7 API symbols are available before running unit tests. A passing CI run still does not prove compatibility with a particular UDM firmware or switch model; controlled hardware testing is required.


## Local Agent request-origin hardening

The Agent now checks the HTTP `Host` header and accepts only `localhost` or `127.0.0.1` on its local port. This is an additional DNS-rebinding defense; CORS origin checks remain in place. The service continues to bind only to loopback. This does **not** enable remote access. A future remote connector must use an authenticated encrypted private tunnel and a separate explicit pairing flow; never change the bind address to `0.0.0.0` as a workaround.

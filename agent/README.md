# NETSORA AI — Local Discovery Agent (MVP)

This is the local-network bridge for the vendor-neutral NETSORA AI dashboard.

## What the current discovery MVP does
- Runs on a computer inside the school network.
- Exposes a loopback-only API at `127.0.0.1:8765`.
- Scans one private IPv4 subnet no larger than `/24`.
- Uses ICMP ping, the operating system ARP cache, reverse DNS, and conservative TCP service probes.
- Returns IP, hostname, MAC when available, open ports, and a tentative device category.

## Important limitations
- Discovery is vendor-neutral, but this MVP is **not yet full vendor identification or device management**.
- Port signatures are clues only; they cannot reliably identify UDM, DrayTek, Cisco, Fortinet, MikroTik, or every server model.
- Accurate vendor/model identification and live telemetry require adapters using SNMPv3 where supported and authenticated manufacturer APIs (UniFi Network API, DrayTek management interfaces, RouterOS API, Cisco APIs/SNMP, FortiOS API, Omada, and others).
- No passwords are stored or accepted by this discovery MVP. It does not change device configurations.
- Remote multi-school access is not implemented. Do not expose this agent or router management ports to the public internet.

## Run locally
Python 3.10+ is required. No third-party packages are needed.

```bash
python netsora_agent.py
```

Then open the NETSORA AI GitHub Pages dashboard and choose **اكتشاف الشبكة**. Enter a private subnet you are authorized to scan, such as `192.168.10.0/24`.

On Windows, allow the local Python process through the local firewall if prompted. The scan is intentionally capped at /24 to prevent unexpectedly scanning a large network.

## Adapter architecture
Every manufacturer integration must normalize into one common inventory model:
- identity: IP, MAC, hostname, vendor, model, serial (when permitted)
- role: router/firewall, switch, server, access point, camera/NVR, printer, endpoint, UPS, attendance device
- health: uptime, CPU, memory, temperature, interfaces, link state, traffic
- events: link changes, resource thresholds, reachability, service health

Read-only access is the default. Any write operation must show the proposed change and require explicit operator approval.

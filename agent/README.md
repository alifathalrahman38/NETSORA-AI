# NETSORA AI — Local Agent 2.5.10

The Python Agent is the local trusted-LAN service for NETSORA AI. It binds to `127.0.0.1:8765`; it is not a cloud relay and does not currently provide remote phone-to-school access.

## Implemented capabilities

- Private IPv4 discovery with ICMP, ARP/neighbor cache, reverse DNS, bounded TCP probes, ONVIF WS-Discovery and SSDP hints.
- Bounded large-scope discovery jobs over up to 1,000,000 private IPv4 addresses across at most 256 non-overlapping CIDRs. The Agent splits scans into /21 units, limits concurrency, reports progress, and retains bounded result sets. Results are progress-reporting and are not restart-resumable.
- Evidence-based vendor/model fingerprint registry. MAC OUI and service/hostname hints are not proof of an exact model.
- ICMP monitoring for 1–100 registered private IPv4 targets per request, detailed Ping (1–10 attempts), on-demand Cloudflare Speed Test and candidate attendance/fingerprint detection.
- RouterOS API-SSL inventory on TCP/8729 for RouterOS 6.49 / 7, including identity, resources, interfaces, addressing, routes, services, ARP, DHCP leases, neighbor discovery and bridge forwarding/port information.
- Read-only UniFi OS / Network API inventory over verified HTTPS.
- Optional SNMPv3 authPriv and SNMPv2c read-only inventory using PySNMP 7 and bounded IF-MIB interface reads. Prefer SNMPv3; SNMPv2c community strings are not encrypted in transit.
- ONVIF/SSDP discovery hints, canonical multi-source inventory merge and explicit per-device capability status.
- Windows credential vault using DPAPI CurrentUser. Only ciphertext is persisted under the signed-in user's LocalAppData. Android has a separate native Android Keystore vault.
- Approval-gated RouterOS management for exactly two initial actions: system identity rename and interface-comment update. This management module is separate from the read-only adapter registry.

## Secure operating boundaries

- Agent binds to loopback only; validate Host and trusted browser Origin. Do not bind to `0.0.0.0`, forward port 8765 or expose RouterOS/SSH/WinBox/camera management ports publicly.
- The Agent's discovery, monitoring and inventory requests accept authorized private IPv4 targets only.
- Credentials for ordinary adapter connections are request-scoped. The dedicated Windows vault encrypts saved credentials with DPAPI CurrentUser. Credentials, approval tokens and communities are never written to audit logs.
- Android credential records are encrypted with AES-256-GCM using an Android Keystore key. No plaintext fallback is used.
- Remote access is disabled. The Android APK does not host the Python Agent; the app has native local Wi-Fi discovery and direct RouterOS API-SSL capability when on a network that can reach the router.
- Full multi-source Agent inventory, large-scope scans, UniFi API and SNMP inventory require the Agent to run on a computer inside the network. Phone-to-Agent remote pairing/tunnel support is not implemented.
- RouterOS API-SSL on Android requires a certificate trusted by Android and matching the router's address. The app does not disable TLS certificate validation.
- RouterOS, UniFi and SNMP integrations have automated tests but are not certified against every physical device. Confirm exact model, firmware, role, certificate and operations before production use.

## API overview

Health and capability:
- `GET /health`
- `GET /capabilities`
- `GET /management/actions` — lists the currently implemented management actions.

Discovery / diagnostics:
- `GET /local-networks`
- `POST /discover` — one private IPv4 /21 or smaller.
- `POST /discover/start` — bounded chunked scan job; maximum 1,000,000 private IPv4 addresses across 1–256 non-overlapping CIDRs.
- `GET /discover/jobs/{job_id}` — progress/result page.
- `POST /discover/cancel`
- `POST /monitor`, `POST /ping`, `POST /speedtest`, `POST /attendance/detect`.
- `POST /ai/diagnose` — evidence-grounded local diagnostic findings from supplied device/metric observations; advisory only, no network writes.
- `POST /ai/anomalies` — robust historical deviation detection from consistent telemetry samples; requires at least five baseline samples by default and never treats missing values as zero.

Inventory:
- `POST /routeros/inventory` — RouterOS API-SSL read inventory.
- `POST /unifi/inventory` — UniFi read inventory.
- `POST /snmpv3/inventory` — SNMPv3 authPriv read inventory.
- `POST /snmpv2c/inventory` — SNMPv2c read inventory.
- `POST /inventory/merge` — canonical merge of observations previously collected by adapters.

Encrypted Windows vault:
- `POST /credentials/save`
- `POST /credentials/load`
- `POST /credentials/delete`

Approval-gated RouterOS management:
- `POST /management/propose` — reads current value and creates a 180-second single-use preview. No write occurs.
- `POST /management/execute` — consumes the proposal after explicit user approval, re-checks the current value, applies only an allowlisted action, then verifies and attempts rollback if needed.

## Management actions and approval rules

Available writes are currently limited to:
1. `routeros.identity.rename` — change the system identity label.
2. `routeros.interface.set_comment` — change the comment on one exact interface ID.

Each proposal is bound to its target host/account, expires after 180 seconds, and is single-use. The Agent stores no password in the proposal. Execution is rejected if the live value differs from the preview. It requires the RouterOS account's write permission and API-SSL. The result is read back; failed verification triggers a best-effort rollback. Audit records store only target/action/time/outcome/verification metadata.

No write action is currently exposed for UniFi, SNMP, ISP/carrier gateways, switches, access points, cameras/NVRs, attendance systems, servers, storage or UPS. Those require separate vendor-specific adapters, capability declarations, approval/rollback design and real-device tests.

## Run locally

Python 3.10+:

```bash
python -m pip install -r agent/requirements.txt
python agent/netsora_agent.py
```

Optional SNMPv3/SNMPv2c support:

```bash
python -m pip install -r agent/requirements-snmpv3.txt
```

Keep the Agent on a computer inside the LAN. Open the NETSORA dashboard on the same computer for Agent-backed browser workflows. Never expose the loopback Agent to the public Internet.

## Validation policy

CI tests prove only the automated tests that ran. They do not prove that every device is supported. For every claimed integration, record exact vendor, model, hardware revision, firmware, connector version, permission role, operations tested, expected/actual fields, certificate behavior, rollback result and date. A vendor profile, protocol name or model hint is not equivalent to a verified working connector.

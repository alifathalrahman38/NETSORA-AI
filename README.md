# NETSORA AI

**NETSORA AI** is a dark, RTL network-operations dashboard with a local discovery Agent and Android/Windows packaging workflows.

## Current release

- Dashboard / Agent: **2.5.10**
- Android: **2.5.10** (versionCode 2510)
- Local Agent listen address: 127.0.0.1:8765
- Remote access: **disabled**
- Vendor adapters: **read-only**

## Components

| Component | Purpose |
|---|---|
| index.html | Responsive network operations dashboard, device inventory, topology groups, traffic view and diagnostics |
| agent/netsora_agent.py | Local discovery, monitoring and HTTP API |
| agent/device_registry.py | Source-aware inventory normalization and deduplication |
| agent/routeros.py | Read-only RouterOS API-SSL adapter for RouterOS 6.49 and 7 |
| agent/unifi.py | Read-only UniFi OS / Network API adapter |
| agent/snmpv3.py | Optional SNMPv3 authPriv read-only adapter |\n| agent/snmpv2c.py | Optional SNMPv2c read-only compatibility adapter |\n| agent/credential_vault.py | Windows DPAPI CurrentUser encrypted credential store |
| android/ | Android WebView application and bounded local-network discovery |
| agent/netsora_desktop.py | Windows desktop launcher |
| sw.js | PWA shell cache and offline navigation fallback |

## Run the dashboard

Open the GitHub Pages site:

https://alifathalrahman38.github.io/NETSORA-AI/

The dashboard can display locally saved inventory without the Agent. Discovery and vendor API reads require the Agent on the same computer.

## Run the local Agent

Requirements: Python 3.10 or newer.

Windows:
1. Download and extract the Windows Agent artifact from GitHub Actions.
2. Run start_windows.bat.
3. Keep the Agent running on the computer connected to the managed LAN.
4. Open the dashboard on that same computer and use the Agent connection check.

Manual Python launch:
- Install dependencies: python -m pip install -r agent/requirements.txt
- Start Agent: python agent/netsora_agent.py

Optional SNMPv3 support:
- Install: python -m pip install -r agent/requirements-snmpv3.txt

Health and capability endpoints:
- http://127.0.0.1:8765/health
- http://127.0.0.1:8765/capabilities

## Inventory backup and restore

- Export the local inventory as JSON or CSV from the dashboard.
- Restore a JSON backup from the dashboard; restore validates the file and merges records without deleting existing entries.
- CSV exports neutralize common spreadsheet formula prefixes.
- The topology view expands each device category in batches of 12, avoiding a large initial render while keeping the full inventory reachable. Device monitoring runs in batches of 100 (the Agent's per-request safety limit), up to 2,046 registered IPv4 addresses; progress is shown and successful earlier batches are retained if a later batch fails.
- Browser inventory and credentials are not synchronized to GitHub.

## Safety boundaries

- Agent binds to loopback only.
- A single low-level discovery unit remains one private IPv4 /21 or smaller (maximum 2,046 usable hosts). The local Agent now accepts chunked discovery jobs covering up to 1,000,000 private IPv4 addresses across up to 256 non-overlapping CIDRs; it splits larger scopes into /21 units, runs at most two jobs concurrently, reports progress, and retains at most 50,000 result rows per job. This is a bounded job engine, not a claim that one phone can probe one million hosts directly. Android native discovery remains bounded and does not yet control these Agent jobs remotely.
- Monitoring API accepts up to 100 private IPv4 targets per request; the dashboard processes registered addresses in sequential batches.
- UniFi and SNMP adapters expose read-only inventory. RouterOS has two initial low-impact write actions: rename router identity and change an interface comment, both previewed and explicitly approved before execution.
- Android now includes an AES-256-GCM credential vault backed by a non-exportable Android Keystore key, with save / restore / delete controls for RouterOS, UniFi and SNMP credentials.
- The Python Agent still handles credentials in memory per request/session. Windows encrypted credential storage is not yet implemented.
- No internet-facing listener, remote relay, or authenticated mobile-to-Agent pairing is implemented. The chunked job API is available only through the loopback-bound Agent on the same computer until the secure mobile pairing workflow is implemented.
- Do not forward TCP port 8765 from a router or firewall.
- Use read-only device accounts and only scan networks you are authorized to administer.

## Build outputs

GitHub Actions produces:
- Android debug APK for installation and testing.
- Windows Agent bundle and Windows desktop launcher.

A Google Play signed AAB is a separate workflow and requires the repository's protected Android signing secrets. A successful debug APK build is not a Play Store release.

## Verification

Run Agent tests:
- PYTHONPATH=agent python -m unittest discover -s agent -p 'test_*.py' -v

Check release metadata:
- python scripts/check_release_metadata.py

Dashboard JavaScript and the service worker are syntax-checked in CI. Hardware integration still needs a controlled field test against the actual RouterOS, UniFi, SNMP, NVR and attendance devices. See `docs/ANDROID_FIELD_TEST_2.5.10.md` before relying on inventory completeness.

## Universal connector architecture

- `docs/UNIVERSAL_CONNECTOR_ARCHITECTURE.md` defines vendor-neutral discovery, capability states, adapter contracts, and release gates.
- `docs/CONNECTOR_VALIDATION_MATRIX.md` tracks implemented methods and the real-device tests required before claiming model compatibility.
- Protocol support is not blanket model support: capabilities are reported per device, firmware, permission and tested operation.


## Credential vault and management approval

- On Android, credential records are encrypted with AES-256-GCM using a key generated and held by Android Keystore. The dashboard offers save, restore and delete controls for RouterOS, UniFi and SNMP credentials.
- Saved credentials are app-private and are not included in JSON/CSV inventory exports or repository files. Android backup is disabled.
- RouterOS / UniFi / SNMP connectors are still read-only in this release. The vault does not imply that device configuration changes are enabled.
- Future write actions must be connector-specific, capability-checked, previewed with exact changes and impact, explicitly approved by the user, and verified after execution. SNMP remains an inventory protocol; management writes should use a supported vendor API or other secure management interface.
- Windows credential records are encrypted with Windows DPAPI CurrentUser and stored under the signed-in user's LocalAppData; no plaintext secret is written to the vault file.\n- Android uses its native Android Keystore vault. The local Agent vault API is exposed only to trusted NETSORA UI origins and loopback requests.\n- Connector write management and real-device management tests remain release gates.


### Windows credential vault API
The Windows Agent exposes three Origin-guarded local endpoints:
- POST /credentials/save — encrypt and store a credential record using Windows DPAPI CurrentUser.
- POST /credentials/load — decrypt a record in the signed-in Windows user context.
- POST /credentials/delete — remove an encrypted record.
Credential IDs are limited to a conservative character set; record size is capped; the API binds to loopback and never logs credential values. On non-Windows systems these endpoints return unavailable rather than falling back to plaintext storage.


### Windows credential vault API
The Windows Agent exposes three Origin-guarded local endpoints:
- POST /credentials/save — encrypt and store a credential record using Windows DPAPI CurrentUser.
- POST /credentials/load — decrypt a record in the signed-in Windows user context.
- POST /credentials/delete — remove an encrypted record.
Credential IDs are limited to a conservative character set; record size is capped; the API binds to loopback and never logs credential values. On non-Windows systems these endpoints return unavailable rather than falling back to plaintext storage.


## Approval-gated management actions

- The local Agent exposes `GET /management/actions`, `POST /management/propose` and `POST /management/execute`.
- Initial executable actions are limited to RouterOS identity rename and interface-comment changes. The proposal reads the current value and displays the exact before/after change; it expires after three minutes and is single-use, bound to the original router/account.
- Execution requires a separate explicit approval click, uses RouterOS API-SSL, verifies the resulting value, and attempts rollback if verification fails. Audit records contain target/action/result metadata only, never credentials.
- These actions are not yet hardware-validated across RouterOS 6.49 and 7. No write actions are advertised for UniFi, SNMP, STC gateways, cameras, servers or other vendor profiles until their own connectors and tests exist.

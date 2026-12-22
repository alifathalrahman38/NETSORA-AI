# NETSORA AI

**NETSORA AI** is a vendor-neutral network operations dashboard, Android application, and local Windows Agent.

## Current build baseline

- Dashboard / Agent: **2.5.10**
- Android: **2.5.10** (versionCode 2510)
- Local Agent: `127.0.0.1:8765`
- Remote phone-to-site access: **disabled**
- Device inventory: read-only by default
- Initial approved management: two low-impact RouterOS actions only

## What is implemented

| Area | Current implementation |
|---|---|
| Android Wi-Fi discovery | Native bounded local IPv4 discovery |
| Android RouterOS | Direct API-SSL read inventory for identity, resources, interfaces, IPs, routes, ARP/DHCP, neighbors and bridge data |
| Windows/Linux Agent | Local discovery, monitoring, large-scope chunked discovery jobs, diagnostics and adapter API |
| RouterOS | API-SSL inventory for RouterOS 6.49 / 7; two separately approval-gated management actions |
| UniFi | Read-only UniFi OS / Network API inventory |
| SNMP | Optional SNMPv3 authPriv and SNMPv2c read-only inventory |
| Device identification | Evidence-based vendor/model hints; unknown data remains unknown |
| Tests | Python Agent/safety tests, dashboard JavaScript syntax check, 50 release-readiness contracts |

A protocol or vendor profile is not a promise that every model or firmware exposes the same features. Exact support requires testing the particular model, firmware, role and operation.

### Evidence-grounded AI diagnostics

- The Diagnostics tab now includes **NETSORA AI · التشخيص الذكي** and calls the local Agent `POST /ai/diagnose` endpoint.
- It analyzes up to 2,000 inventory records plus metric fields that are actually present in the local inventory. Missing measurements remain unknown; the UI does not fabricate latency, packet loss, CPU or throughput values.
- Findings include observed evidence, possible causes, safe verification steps and caveats. Device-level Ping latency and interface down-state are analyzed when supplied by inventory. The current engine is explainable local rules, not a connected generative LLM; it works without a paid AI API.
- The panel requires the local Agent to be running and reachable from the dashboard. It is advisory/read-only and reports zero actions executed. A future cloud LLM can be added behind an authenticated server, never by embedding a secret in the APK or GitHub Pages.


## Secure credential storage

- **Android:** AES-256-GCM encryption with a non-exportable key held by Android Keystore. The dashboard offers save, restore and delete controls for RouterOS, UniFi and SNMP credentials.
- **Windows:** Windows DPAPI CurrentUser protection. Encrypted records are stored under the signed-in user's LocalAppData; the vault file does not contain plaintext passwords.
- Credentials are not included in JSON/CSV inventory exports, Git commits, management audit entries or diagnostic logs.
- Android app backup is disabled. If the app is uninstalled or its Keystore key is invalidated, saved credentials may no longer be recoverable.
- Windows vault endpoints are available only through the loopback Agent and a trusted NETSORA UI Origin. Other desktop OSes do not silently fall back to plaintext storage.

## Management requires explicit approval

The first management actions are intentionally narrow:

1. Rename the RouterOS system identity.
2. Change the comment/description on one exact RouterOS interface.

The operator requests a preview first. NETSORA reads the current value and presents the before/after values and the previous value for rollback. The proposal is single-use, bound to the router and account, and expires after 180 seconds. The app re-checks the current value before writing, executes only after a separate approval click, then reads the result back. If verification fails, it attempts rollback and reports whether the rollback was verified.

These initial actions require RouterOS write permission and a trusted API-SSL certificate. They have passed automated tests, but still need controlled real-device validation on the exact RouterOS 6.49 / 7 hardware before production use.

UniFi, SNMP, carrier gateways, cameras/NVRs, switches, servers, attendance systems and other vendor profiles remain read-only or discovery-only until their own vendor-specific write connector, approval workflow, rollback and real-device tests are implemented. AI suggestions never execute device changes by themselves.

## Android and Agent operating model

- The Android APK does **not** host the Python Agent.
- Android performs built-in local Wi-Fi discovery and can connect directly to a RouterOS device over TCP/8729 API-SSL when the phone can reach it and the certificate is trusted by Android and matches the router address.
- Full multi-source inventory, UniFi/SNMP Agent adapters, monitoring and large-scope discovery jobs require the Python Agent on a computer inside the target network.
- The Agent binds to loopback only. Do not forward its port or any router management port to the public Internet.
- Large-scope Agent discovery supports bounded, chunked private IPv4 jobs, reports progress and retains bounded results. This is not a claim that the phone can directly scan a million addresses.
- Secure phone-to-school pairing, private tunnel enrollment and remote monitoring from an unrelated external network are not implemented.

## Run the dashboard and Agent

Open the dashboard:

https://alifathalrahman38.github.io/NETSORA-AI/

For full Agent-backed inventory on Windows:

1. Download the Windows Agent artifact from the GitHub Actions run linked below.
2. Extract it and run `start_windows.bat`.
3. Keep the Agent on the computer connected to the target network.
4. Open the dashboard on that same computer and check the Agent connection.

Manual Python launch (Python 3.10+):

```bash
python -m pip install -r agent/requirements.txt
python agent/netsora_agent.py
```

Optional SNMP support:

```bash
python -m pip install -r agent/requirements-snmpv3.txt
```

## Network tools

- Ping and reachability monitoring use bounded private IPv4 targets. A missing ICMP reply does not prove that a device is offline.
- Speed Test is on-demand and measures from the device running the selected test engine; Wi-Fi signal, server distance and network load affect results.
- Attendance/fingerprint detection is a candidate classification based on available service/hostname evidence. It does not invent an exact manufacturer or model.
- ONVIF/SSDP and MAC OUI results are discovery evidence, not guaranteed device identity.
- Full model, firmware, port and VLAN information appears only when the target or an authorized controller exposes it.

## Build artifacts and verification

Latest successful build (commit `8a88a19247ca57abb5dac7546c43e1766cd760bd`):

[Open GitHub Actions build and download artifacts](https://github.com/alifathalrahman38/NETSORA-AI/actions/runs/50975350072)

Available artifacts in that run:
- `NETSORA-AI-Android-release-APK` — signed APK.
- `NETSORA-AI-Android-debug` — debug APK.
- `NETSORA-AI-Windows-Desktop` — Windows Agent and desktop package.

CI completed successfully for Agent tests, dashboard JavaScript, 50 release-readiness contracts, Android debug APK, Android release APK signing/build, Windows Agent packaging and Windows desktop launcher. A successful build is not proof of hardware interoperability.

A Google Play AAB is a separate release workflow. The signed APK is for direct installation/testing, not a Play Store publication.

## Field validation still required

Before relying on NETSORA in a production network, test the exact router, controller, switch, camera/NVR, server and attendance models with the intended firmware, permissions and TLS certificates. In particular, test RouterOS API-SSL trust, inventory accuracy, preview, approved write, result verification and rollback. Do not infer compatibility for a whole vendor from one model.

## Global product architecture

The vendor-neutral product principles, distributed-agent model, evidence-based device identity, AI safety contract, security baseline and staged global-readiness roadmap are documented in [Global Product Architecture](docs/PRODUCT_ARCHITECTURE_GLOBAL.md). This roadmap distinguishes current capabilities from future work and requires real-device validation before a feature is described as production-ready.

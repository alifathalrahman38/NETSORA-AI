# NETSORA AI — Local Agent 0.5.10

This Python service is the trusted-LAN bridge used by the NETSORA AI dashboard. It is not a cloud relay and does not currently provide phone-to-school remote access.

## Current capabilities

- Runs on a computer inside the network and binds to `127.0.0.1:8765` only.
- Discovers private IPv4 networks up to one `/21` (2,046 usable addresses) using ICMP, the local ARP cache, reverse DNS, and conservative TCP probes; loopback and link-local ranges are rejected.
- Adds vendor-neutral ONVIF WS-Discovery and SSDP multicast probes during LAN discovery. ONVIF camera/NVR model or scope strings and management endpoint hints are recorded when devices announce them; multicast can be blocked by VLANs, Wi-Fi client isolation, firewalls, or device settings.
- Uses a shared extensible vendor fingerprint registry for network/security, camera/NVR, Wi-Fi, server/virtualization, NAS/storage, printer and UPS families (see `vendor_registry.py`). It covers common ecosystems including Cisco/Meraki, Huawei/H3C, HPE/Aruba, Juniper, Fortinet, Palo Alto, Check Point, SonicWall, Sophos, WatchGuard, MikroTik, Ubiquiti, TP-Link/Omada, Ruijie, Ruckus, Cambium, Extreme, Netgear, D-Link, Zyxel, Grandstream, Hikvision, Dahua, Axis, Uniview, Hanwha, Bosch, Vivotek, Reolink, Avigilon, Pelco, Tiandy, TVT, Milesight, ZKTeco, Anviz, Suprema, Dell, Lenovo, Supermicro, Fujitsu, IBM, VMware, Microsoft, Proxmox, Nutanix, Synology, QNAP, TrueNAS, NetApp, APC, Eaton, Vertiv and common printer brands. This is a growing fingerprint catalogue, not a guarantee that every model or API is supported. MAC OUI is only a manufacturer hint, not a guaranteed exact model.
- Reports IP, hostname, MAC when available, open ports, tentative device type/vendor, confidence, and evidence. Fingerprint/attendance and NVR classifications are clues, not guaranteed identification.
- Normalizes device MAC identities conservatively: accepts individual unicast addresses, skips multicast/group, all-zero, broadcast, and malformed values, and continues to later adapter aliases when an earlier MAC field is invalid.
- RouterOS bridge-host enrichment applies the same unicast-MAC checks before creating or enriching an inventory record; invalid bridge entries are ignored rather than displayed as devices.
- Provides bounded ICMP monitoring for 1–100 previously registered private IPv4 addresses through `POST /monitor`, plus detailed single-target Ping statistics through `POST /ping` (1–10 probes, private IPv4 only).
- Provides an on-demand Cloudflare-based speed test through `POST /speedtest` (fixed provider endpoint, bounded 5 MiB download and 1 MiB upload, timeouts; measures from the computer running the Agent).
- Provides attendance/biometric device candidate detection through `POST /attendance/detect` for up to 100 private IPv4 targets. It uses hostnames and service evidence such as TCP/4370; it never invents an exact model and reports the vendor/model as unconfirmed without stronger device evidence.
- Provides read-only RouterOS API-SSL inventory through `POST /routeros/inventory`, targeting private IPv4 addresses on TCP/8729. The adapter allowlists print-only commands and supports RouterOS 6.49 and 7. It combines ARP and DHCP leases with RouterOS neighbor discovery (MNDP/LLDP) and bridge forwarding-table observations to enrich device identity and switch-port/VLAN hints where the router exposes them.
- Provides read-only UniFi OS/UDM inventory through `POST /unifi/inventory`, using verified HTTPS.
- Provides read-only SNMPv3 authPriv and SNMPv2c inventory through `POST /snmpv3/inventory` and `POST /snmpv2c/inventory`, using the optional PySNMP 7 dependency and bounded IF-MIB interface reads. SNMPv3 is preferred; SNMPv2c should be limited to trusted management LANs with a dedicated read-only community. SNMP sysDescr/sysName and enterprise identities are used only as evidence; opaque OIDs are not converted into invented vendor/model values. Standard interface-table OIDs are grouped into readable port records (name, type, MTU, speed, MAC, administrative/operational state, and octet counters); an enterprise OID is never mislabeled as a hardware model.
- Provides a canonical cross-source registry through `POST /inventory/merge`. Submit observations grouped under source names (for example `routeros`, `unifi`, `snmpv3`, `local_discovery`); it deduplicates by normalized MAC first and private IPv4 second, retains source records, and reports conflicting identity fields for review. It does not itself connect to those adapters.
- Checks request Host headers and browser Origin headers as additional local-service protections.
- Reports Agent uptime and explicit discovery/monitoring limits through `/health` and `/capabilities`.
- Rejects loopback, link-local, multicast, unspecified, reserved, and public targets for discovery and monitoring.

## Important boundaries

- **Remote access is not implemented.** The Android APK is a WebView shell with limited native discovery; it does not host this Python Agent and cannot securely reach an Agent inside the school from an outside network.
- The browser dashboard's local connection mode expects the browser and Agent to run on the same computer. A GitHub Pages dashboard opened on a phone does not make the school's loopback Agent reachable.
- Do not bind the Agent to `0.0.0.0`, forward TCP/8765, expose RouterOS API ports, or publish credentials to the internet.
- A future remote mode must use an outbound, authenticated, encrypted private tunnel (for example, a managed WireGuard-based private network), explicit device enrollment/pairing, per-device revocation, and a narrowly scoped authenticated Agent interface. It must be tested from an external network before being described as working.
- RouterOS, UniFi, and SNMP adapters have unit/input tests, but have not yet been certified against the school's physical RB3011, UDM, switches, NVRs, or attendance terminals. Use a dedicated least-privilege account and trusted certificates.
- Discovery may miss devices that block ICMP and are absent from the host computer's ARP cache. MAC addresses are only available when the operating system has learned them. Port/OUI-based vendor and device labels are estimates.
- Android native discovery supports one private IPv4 subnet from `/21` through `/30` at a time; the Python Agent supports up to `/21`.

## Run locally

Python 3.10+ is required. Core discovery uses the Python standard library.

```bash
cd agent
python netsora_agent.py
```

The Agent listens on `http://127.0.0.1:8765`. On the same computer, open the NETSORA AI dashboard and select network discovery. Allow the local Python process through the computer's firewall if prompted.

For SNMPv3, install the optional dependency:

```bash
python -m pip install -r requirements-snmpv3.txt
```

## API overview

- `GET /health` — local Agent health and version.
- `GET /capabilities` — reports implemented adapters and explicitly reports remote access as unavailable.
- `POST /profiles/validate` — validates a school/company deployment profile (private IPv4 CIDRs, adapter IDs, departments/VLANs) in memory; it does not persist profiles or accept credentials.
- `POST /discover` — synchronous local subnet discovery, maximum one `/21`.
- `POST /discover/start` — starts a bounded background job over 1–256 non-overlapping private IPv4 CIDRs, up to 1,000,000 addresses total. The Agent splits ranges into `/21` scan units and returns a job ID immediately.
- `GET /discover/jobs/{job_id}` — reads progress and final results for a discovery job.
- `POST /discover/cancel` — requests cancellation of a running discovery job.
- `POST /monitor` — bounded ICMP status checks for 1–100 private IPv4 targets.
- `POST /ping` — detailed ICMP statistics for one private IPv4 target; JSON body: `{"ip":"10.0.0.1","count":4}`.
- `POST /speedtest` — on-demand Cloudflare download/upload/latency measurement from the Agent host; uses fixed Cloudflare endpoints and bounded transfer sizes.
- `POST /attendance/detect` — candidate attendance/biometric device scan; JSON body: `{"ips":["10.0.0.10"]}` (1–100 private IPv4 targets). Exact vendor/model is not guaranteed.
- `POST /routeros/inventory` — read-only RouterOS inventory; request includes `host`, `username`, `password`, and optional `port` (default 8729).
- `POST /unifi/inventory` — read-only UniFi inventory; request includes `host`, `username`, `password`, and optional `site`.
- `POST /snmpv3/inventory` — read-only SNMPv3 authPriv inventory;
- `POST /snmpv2c/inventory` — read-only SNMPv2c inventory; JSON body: `{"host":"10.0.0.2","community":"READ_ONLY_COMMUNITY"}`. Prefer SNMPv3 because v2c community strings are not encrypted in transit.
- `POST /inventory/merge` — merge previously collected adapter observations into one canonical device list; JSON body: `{"sources":{"routeros":[...],"snmpv3":[...],"local_discovery":[...]}}` (up to 12 sources and 2,048 rows per source); requires `host`, `username`, `auth_key`, and `priv_key`, with optional protocol and port fields.

Credentials are request-scoped and are not intentionally written to disk or returned in API responses. Do not put real credentials in source control, chat, screenshots, shell history, or support tickets.

## Security and operating model

The current Agent is designed for same-computer browser access only. It binds to loopback, checks the Host header against localhost values, and restricts browser origins to the published dashboard and local development origins. These controls reduce exposure but are not a substitute for authentication or a VPN.

For a future remote deployment, keep the Agent private on the school-side host and connect the phone and host through an authenticated encrypted private network. The remote design must not rely on public port forwarding. Before enabling it, add pairing and revocation, authenticated requests, strict target/network authorization, replay protection, audit-safe logging, and external-network security tests.

## Common inventory model

Adapters should normalize supported device information into:
- Identity: IP, MAC, hostname, vendor, model, serial (when available and authorized); RouterOS neighbor identity/platform/version/board when advertised.
- Topology hints: bridge, learned bridge port, and VLAN ID from the RouterOS bridge host table when available.
- Role: router/firewall, switch, server, access point, camera/NVR, printer, endpoint, UPS, attendance device.
- Health: uptime, CPU, memory, temperature, interfaces, link state, and traffic when the device exposes them.
- Events: link changes, resource thresholds, reachability, and service health.

Read-only access is the default. Any future write operation must display the proposed change and require explicit operator approval.


## 0.5.7
- Hardened HTTP request framing and JSON object validation.
- Added no-store and anti-sniff response headers.
- Improved inventory identity safety for reused IP addresses and special-use ranges.


## 0.5.7
- Safe JSON inventory restore and CSV formula-injection protection in the dashboard.
- Clear identity-collision warnings when a private IP is reused by a different MAC.
- Continue inventory merge even when the browser cannot persist its source cache.


## 0.5.8
- Aligned the Agent documentation with the 0.5.8 dashboard and Android release.
- Documented the bounded school-scale monitoring model: the dashboard batches up to 2,046 registered private IPv4 addresses into Agent requests of at most 100 targets each.
- Clarified that monitoring uses ICMP and that missing ping replies do not prove a device is offline.
- Added baseline and subsequent online/offline state-transition history in the dashboard; the Agent remains loopback-only and vendor integrations remain read-only.
- Release-readiness checks are static safeguards and do not replace physical-network validation.


## Vendor-neutral camera and Wi-Fi discovery

Automatic discovery is evidence-based, not a promise to support every hardware model. ONVIF-compatible cameras/NVRs can announce themselves using WS-Discovery; SSDP devices may expose server, USN and location hints. SNMPv3 can reveal vendor, sysDescr/model text and interface data when enabled with authorized credentials. MAC OUI and TCP service fingerprints provide weaker clues. Wi-Fi AP/controller identification is best-effort unless the vendor exposes standard SNMP/LLDP/SSDP or a supported authenticated management API. Per-vendor controller APIs require separate adapters, credentials and model/firmware validation; the existing UniFi adapter is the only controller API currently implemented. Client counts and NVR channel status must not be inferred from device presence alone.


## Multi-vendor deployments

Each school/company can use a different mix of firewall/router, switching, Wi-Fi controller, camera/NVR, server/virtualization, storage, UPS and attendance vendors. NETSORA normalizes observations from standards-based discovery and authorized adapters into one device registry. Current implemented integrations are: generic ONVIF WS-Discovery (camera/NVR discovery only, not channel administration), generic SNMPv3 read-only identity/interface inventory, RouterOS read-only API-SSL, and UniFi read-only API. Other brands in `vendor_registry.py` are fingerprint profiles: they can be identified when sysDescr/sysName, LLDP/SSDP/ONVIF or other explicit evidence reveals them, but their proprietary controller/NVR/server APIs are not yet implemented. Exact model, Wi-Fi client count, camera channel state, server health and storage metrics require a supported authenticated adapter and least-privilege credentials. Unknown devices remain unknown rather than receiving guessed model names.


## Pluggable adapter framework

The Agent exposes an explicit adapter catalogue through `GET /capabilities`.
The framework in `adapter_framework.py` separates:

- **Implemented connectors**: RouterOS API-SSL, UniFi read-only API, generic SNMPv3 and SNMPv2c inventory, ONVIF discovery and SSDP discovery.
- **Vendor capability profiles**: manufacturer/category profiles that guide detection and future connector selection. A profile is not a working proprietary API connector.
- **Normalized observations**: adapters can map their permitted fields into a source-tagged common record without inventing missing vendor, model, channel, or client data.

New integrations should register a unique adapter ID, vendor/category coverage, transport, capability list, read-only mode, and required credential field names. Execution is injected by trusted application code; network responses cannot name or dynamically import Python modules. Credentials are request-scoped, are never persisted by this framework, and must not be logged. This release rejects write-capable adapters.

A school or company can therefore have a deployment profile containing any combination of router/firewall, switching, Wi-Fi, camera/NVR, server/virtualization, storage, attendance, printer and UPS devices. The framework advertises which connectors are actually implemented; unsupported vendor APIs remain clearly marked as capability profiles until a tested connector is added.


Example deployment profiles can select different adapter combinations and department VLANs per site. The current endpoint validates a profile only; persistent multi-site profile storage and UI management are future work.


## One-tap local network scan

The local Agent can now determine IPv4 subnet(s) from the computer's network interfaces.
`GET /local-networks` lists detected private networks. A `POST /discover` request may omit
`cidr` when exactly one suitable network is detected; the Agent selects that local
subnet and performs the bounded discovery scan. If several interfaces/networks exist,
the Agent refuses to guess and asks the UI/operator to select the intended network.
This is important on school/company computers with separate management, camera and
staff VLAN interfaces. Discovery is read-only and limited to one private IPv4 /21.


## Secure credential storage and approval-gated management

- On Android the dashboard uses a native AES-256-GCM vault backed by Android Keystore. On Windows the dashboard uses the local Agent's DPAPI CurrentUser vault. Both support save, restore and delete; neither writes plaintext credentials to its vault file.
- Windows vault endpoints are POST `/credentials/save`, `/credentials/load` and `/credentials/delete`. They are protected by loopback Host validation and the allowlisted NETSORA UI Origin.
- `GET /management/actions` lists implemented write actions. The initial RouterOS-only set is identity rename and interface-comment update.
- `POST /management/propose` reads and returns the exact current/desired value; it performs no write. The approval token expires after 180 seconds, is single-use, and is tied to the original host/account.
- `POST /management/execute` consumes the proposal and performs the allowlisted RouterOS API-SSL operation only after the dashboard asks the operator to approve. The Agent re-reads the value to verify it and attempts rollback if verification fails.
- The current write-action set is intentionally small and not yet field-certified against physical RouterOS 6.49/7 devices. UniFi, SNMP, carrier gateways, camera/NVR, server, switch and other profiles remain read-only or discovery-only until a corresponding vendor connector, approval workflow and real-device tests are added.
- The audit file contains action metadata and outcomes only; it does not contain passwords, approval tokens or community strings.

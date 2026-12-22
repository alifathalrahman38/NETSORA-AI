# NETSORA AI — Connector Validation Matrix

This is a release gate and a record template. A blank or "not tested" cell is not a pass.

| Connector / method | Intended scope | Current implementation status | Required validation before claiming support |
|---|---|---|---|
| ARP / OS neighbor cache | Local IPv4 neighbor identity and MAC where visible | Implemented in local discovery; OS-dependent | Linux/Windows/Android behavior; missing-MAC and stale-entry cases |
| ICMP | Reachability hint and monitoring | Implemented | Packet loss, blocked ICMP, latency and timeout behavior; never equate no reply with offline |
| TCP service probes | Reachability/service hints | Implemented, bounded | Slow services, firewall drops, false positives and timeout handling |
| DNS / reverse DNS | Hostname hints | Implemented where resolver responds | Missing, stale and conflicting PTR records |
| mDNS | Local service discovery | Verify exact code path before claim | Multicast/VLAN isolation, malformed records and service identity |
| SSDP | Service discovery hints | Implemented | Multicast blocked, malformed headers, untrusted LOCATION handling |
| ONVIF WS-Discovery | Camera/NVR discovery hints | Implemented | Real camera/NVR tests, multiple vendors, multicast/VLAN restrictions; discovery is not channel administration |
| SNMPv1/v2c | Standard MIB inventory | Not established as a working connector in current documented baseline | Implement separately; community handling, least privilege, standard MIB parsing, real device matrix |
| SNMPv3 authPriv | Standard identity/interface inventory | Implemented as optional read-only connector | Auth/privacy protocols, credentials, permissions, model-specific MIB availability and real devices |
| LLDP / CDP / MNDP | Neighbor/topology evidence | Some RouterOS neighbor enrichment documented; generic coverage must not be assumed | Per-protocol parser tests and real switch/router outputs; confirm direction/port/VLAN accuracy |
| RouterOS API-SSL | RouterOS 6.49 and 7 inventory + initial write actions | Read-only inventory implemented; identity rename and interface-comment writes are proposal/approval-gated in code | Test both major versions and real hardware; verify preview, write permissions, exact before/after, rollback, audit redaction and no interruption |
| UniFi Network API | UniFi controller/device/client inventory | Implemented | Real controller/firmware versions, role permissions, TLS, pagination and unavailable fields |
| STC 5G / carrier gateways | Model-specific gateway metrics | No universal connector established | Identify exact model/firmware and exposed local API/SNMP; otherwise show only generic discovery evidence |
| Cisco / Huawei / Aruba / TP-Link / Ruijie / Ruckus and others | Vendor-specific controller/device functions | Fingerprint/profile coverage is not a connector | Separate adapter, documented model/firmware support and real-device validation for each claimed operation |
| Camera/NVR vendor APIs | Channels, recording, camera health | Not established by ONVIF discovery alone | Separate authenticated adapter and model/firmware tests |
| Server / hypervisor APIs | CPU, memory, storage, VM health | No general connector implied by vendor profile | Separate secure API/agent connector and real platform tests |
| Printer / attendance / UPS APIs | Consumables, events, attendance/UPS metrics | Discovery hints only unless a specific adapter is implemented | Separate connector and real-device tests; never infer business data from a device fingerprint |

## Real-device test record

Copy this record for each model/firmware combination:

- Vendor / exact model:
- Hardware revision:
- Firmware / OS version:
- Connector and version:
- Protocol / transport:
- Test date and test environment:
- Credentials / role (never record the secret):
- Operations attempted:
- Expected fields:
- Actual fields:
- Unsupported or permission-gated fields:
- Timeout / error behavior:
- Security checks (read-only, TLS, redaction):
- Result: PASS / FAIL / PARTIAL
- Evidence reference (sanitized logs or test report):

## Status vocabulary

- **Implemented** means executable code exists; it does not mean every model works.
- **Unit-tested** means automated tests cover code paths; it does not prove hardware interoperability.
- **Integration-tested** means tested against a real device in a controlled environment.
- **Supported** means the exact claimed model/firmware and listed operations passed the required tests.
- **Profile only** means recognition hints exist but no working vendor API connector is available.

Release rule: show exact per-device capability and test status. Never turn a vendor profile or protocol name into a blanket compatibility claim.

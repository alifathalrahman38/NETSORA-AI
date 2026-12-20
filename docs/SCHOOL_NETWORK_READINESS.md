# NETSORA AI — School Network Readiness Checklist

Use this checklist before enabling discovery or connecting vendor adapters on a school LAN. The Agent is read-only; this document does not authorize changing production switch, router, camera or attendance settings.

## 1. Network foundation
- [ ] Record the router model, RouterOS version and management IP.
- [ ] Record each WAN uplink and its gateway.
- [ ] Record LAN subnets, DHCP scopes, DNS servers and default gateways.
- [ ] Identify core, distribution and access switches.
- [ ] Record switch model, firmware, management IP and uplink port.
- [ ] Label every cable and patch-panel port.
- [ ] Record uplink speed, duplex and link state.
- [ ] Identify loops, redundant links and spanning-tree root.
- [ ] Record PoE budget and per-port power draw.
- [ ] Keep a current configuration backup outside NETSORA.

## 2. Segmentation and access
- [ ] Define separate management, administration, boys, girls, CCTV, attendance, servers and guest segments where policy requires.
- [ ] Assign VLAN IDs and IP scopes from an approved addressing plan.
- [ ] Confirm inter-VLAN routing is deliberate and documented.
- [ ] Permit management access only from authorized IT workstations.
- [ ] Restrict camera/NVR access to approved viewer and administrator networks.
- [ ] Restrict attendance-device access to the attendance system.
- [ ] Prevent guest Wi-Fi from reaching management, CCTV and attendance networks.
- [ ] Document DHCP relay, DNS and NTP dependencies.
- [ ] Avoid overlapping subnets across WAN routers and LAN segments.
- [ ] Test access policies with approved test accounts before production changes.

## 3. Device inventory
- [ ] Confirm the discovered IP belongs to the intended device.
- [ ] Verify MAC address against the switch or router neighbor table.
- [ ] Verify manufacturer and model from device identity, not only port guesses.
- [ ] Mark hostname-only or port-based classifications as provisional.
- [ ] Record serial number only when supplied by a trusted adapter.
- [ ] Record building, floor, room, rack and switch port.
- [ ] Record VLAN/PVID from the managed switch or router.
- [ ] Record PoE status only when the switch reports it.
- [ ] Record first-seen and last-seen timestamps.
- [ ] Review duplicate IP, duplicate MAC and identity-conflict warnings.

## 4. Cameras and NVR
- [ ] Record NVR model, firmware, management IP and camera count.
- [ ] Record camera IP, MAC, channel and switch port.
- [ ] Confirm PoE capacity and camera link stability.
- [ ] Keep camera and NVR credentials separate from general user accounts.
- [ ] Restrict remote viewing to approved encrypted vendor/cloud or VPN mechanisms.
- [ ] Do not expose NVR or camera ports directly to the public internet.
- [ ] Verify retention, time synchronization and storage health in the NVR interface.
- [ ] Confirm camera visibility from the authorized monitoring network.

## 5. Attendance and access control
- [ ] Record attendance terminal model, firmware, IP and MAC.
- [ ] Confirm the attendance server and required protocol.
- [ ] Restrict terminal access to the attendance server and IT administrators.
- [ ] Do not infer a terminal model from a single open port.
- [ ] Keep biometric records and credentials outside the network inventory export.
- [ ] Verify NTP and local time consistency.

## 6. Monitoring and operations
- [ ] Start with a small approved subnet before a larger scan.
- [ ] Use read-only RouterOS, UniFi and SNMPv3 accounts.
- [ ] Confirm TLS certificate trust for API-SSL and UniFi HTTPS.
- [ ] Review device counts and discovery-source provenance.
- [ ] Treat blocked Ping as unknown rather than proof of outage.
- [ ] Compare interface counters across two samples before interpreting Mbps.
- [ ] Set per-port thresholds only after observing normal traffic.
- [ ] Review alert history and false positives.
- [ ] Export JSON and CSV inventory snapshots after approved maintenance.
- [ ] Keep a change log for all work performed outside NETSORA.

## 7. Safety and recovery
- [ ] Confirm Agent is listening on loopback only.
- [ ] Keep remote access disabled until authenticated pairing and encrypted transport exist.
- [ ] Never port-forward Agent TCP/8765.
- [ ] Do not store router, NVR or attendance passwords in exported inventory.
- [ ] Verify configuration backups and a tested restore procedure.
- [ ] Schedule scans outside critical exam, attendance and school-opening periods.
- [ ] Obtain approval before scanning third-party, provider or shared networks.
- [ ] Document who can access exported network inventory.

## NETSORA limitations to remember
- The current Agent discovery ceiling is one private IPv4 /21 per request.
- Ping monitoring accepts at most 100 private IPv4 targets per request.
- Vendor adapters are read-only.
- The dashboard topology groups devices by category; it does not prove physical cabling or live switch-to-switch links unless a source provides that topology.
- Remote access is not implemented in this release.

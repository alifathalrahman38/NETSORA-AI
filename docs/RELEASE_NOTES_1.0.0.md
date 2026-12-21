# NETSORA AI 1.0.0 — Release candidate notes

## Version identifiers
- Dashboard / PWA: 1.0.0
- Local Agent: 1.0.0
- Android versionName: 1.0.0
- Android versionCode: 18
- Windows desktop bundle: built from the same 1.0.0 source revision

## Included capabilities
- Arabic RTL network operations dashboard and local device inventory.
- Bounded private IPv4 discovery and monitoring.
- Device classification with evidence-aware confidence; exact model is shown only when supplied by a supported device response.
- Read-only MikroTik RouterOS API-SSL support for RouterOS 6.49 and 7.
- Read-only UniFi API and optional SNMPv3 authPriv inventory integrations.
- Local inventory export and restore.
- Android local Wi-Fi discovery and Windows local Agent packaging.

## Security boundaries
- The local Agent binds to 127.0.0.1 only.
- Discovery is limited to one private IPv4 /21 or smaller.
- RouterOS, UniFi and SNMP integrations are read-only.
- Credentials are not persisted by the adapters.
- Remote access and cloud relay remain disabled.
- No paid service is enabled.

## Release qualification
The GitHub Actions build and automated tests are required gates. They do not replace a controlled field test against real school network equipment. Use `docs/ANDROID_FIELD_TEST_1.0.0.md` and compare results with router/controller inventories before describing the release as field-validated.

## Known limitations
- Android may not expose ARP/MAC information on every device or OS build.
- VLAN boundaries, Wi-Fi client isolation, firewall rules and closed services can hide devices.
- TCP fingerprinting cannot prove exact device model or firmware.
- A phone connected to one segment cannot enumerate every isolated network segment.
- Remote monitoring from outside the site is not part of this release.

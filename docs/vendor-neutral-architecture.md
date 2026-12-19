# NETSORA AI — Vendor-neutral platform architecture

## Product definition
NETSORA AI is a multi-vendor network operations platform for schools and multi-site organizations. It must not require a school to use MikroTik, UniFi, DrayTek, or any single manufacturer.

## Discovery layer (manufacturer independent)
1. Subnet and host discovery: ICMP, ARP/neighbour tables, DNS/reverse DNS.
2. Service fingerprinting: conservative TCP service checks; results are clues, not proof of vendor identity.
3. Identity enrichment: MAC OUI lookup, DHCP/DNS names, LLDP/CDP where accessible.
4. SNMP discovery and inventory, preferably SNMPv3.
5. Optional authenticated API/SSH/WinRM connectors, selected by device capability and explicit operator configuration.

## Device families
- Routers and firewalls: Ubiquiti UniFi gateways/UDM, DrayTek, MikroTik, Cisco, Fortinet, Sophos, Juniper, TP-Link Omada, Huawei and others.
- Switching: managed and unmanaged switches; LLDP/CDP and SNMP where supported.
- Wireless: UniFi, Omada, Aruba, Cisco, Huawei and standalone access points.
- Compute: Windows/Linux servers, virtualization hosts, NAS.
- Physical security: NVRs and IP cameras from supported manufacturers.
- Other assets: printers, UPS, attendance/fingerprint terminals, desktops and laptops.

## Normalized inventory schema
Every connector maps its data to a common object:
`id, site_id, ip, mac, hostname, vendor, model, serial, category, firmware, interfaces, health, metrics, last_seen, capabilities`.

A connector must declare supported capabilities rather than assuming all devices expose the same controls. For example, an unmanaged switch may be discoverable but provide no management telemetry.

## Connector roadmap
1. Generic discovery and inventory (current local agent MVP).
2. SNMPv3 read-only adapter for common routers, switches, UPS and printers.
3. UniFi Network API adapter for UDM and UniFi-managed sites.
4. DrayTek adapter using supported management/API/SNMP features.
5. MikroTik RouterOS API adapter for RouterOS 6.49 and 7.
6. Cisco, Fortinet, Omada, Aruba, Huawei and other adapters based on available APIs and tested hardware.
7. Server adapters for Windows and Linux.
8. Alerting, topology mapping, multi-site tenancy and secure remote relay.

## Security requirements
- The local agent initiates outbound encrypted connections for remote management; do not expose management ports publicly.
- Use per-site enrollment, device-scoped credentials, least privilege and encrypted secret storage.
- Read-only by default. Mutating actions require a preview, operator approval, audit record and rollback plan where possible.
- Discovery must be rate-limited and restricted to authorized private networks.
- Never claim a device is fully supported merely because it responds to ping or has an open web port.

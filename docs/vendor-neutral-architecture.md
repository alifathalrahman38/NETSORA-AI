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


## Biometric and attendance devices
Fingerprint terminals and attendance controllers are first-class inventory categories, not an afterthought. Discovery should capture IP, MAC, hostname, vendor, model, firmware, location/site, reachability, open services and last-seen time where available. Identification can use OUI, DHCP/DNS names, SNMP system fields, documented vendor APIs and approved device integrations. A generic port scan alone must never be presented as a confirmed fingerprint-terminal identity. Attendance data and biometric templates are sensitive: inventory/health monitoring must not collect fingerprint images, templates or employee attendance records unless a separately authorized integration explicitly requires them and the organization has an appropriate lawful basis and access policy.

## Server and dashboard access control (mandatory)
- No anonymous access to NETSORA AI, its server administration panel, APIs, or inventory data. Require an individual username and password before showing protected information.
- Enforce authentication server-side on every protected route/API; hiding a page or button in the browser is not access control.
- Store password hashes only, using Argon2id (preferred) or bcrypt with appropriate parameters; never store or log plaintext passwords.
- Use role-based access control (administrator, operator, read-only) and per-school/site scope.
- Require HTTPS. Add MFA for privileged accounts, login throttling, temporary lockout/backoff, session expiry/revocation, CSRF protection and audit logs.
- Do not publish the management server, database, SSH, Winbox, SNMP or device APIs directly to the public internet. Restrict server administration to a VPN or allowlisted trusted network; expose only the authenticated HTTPS application gateway if remote use is required.
- A device's private IP may still be visible to authorized network users; security comes from firewall/ACL policy, authentication, least privilege and segmentation, not from treating an IP address as a password.
- Keep device credentials in an encrypted server-side secret store, never in browser localStorage or source code. Use read-only credentials wherever possible.

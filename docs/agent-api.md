# NETSORA AI Agent API Contract

**Prototype version:** 0.2.0  
**Scope:** Read-only monitoring of MikroTik RouterOS 6.49 and 7.

## Authentication

Every endpoint requires:

```http
Authorization: Bearer <NETSORA_AGENT_TOKEN>
```

A missing server token returns HTTP 503. An invalid or missing request token returns HTTP 401.

## Endpoints

### `GET /health`

Returns agent status and version. This verifies the agent process, not the router connection.

### `GET /api/router/overview`

Returns router identity, system resource information, routerboard information, and a normalized list of interfaces. Interface counters are supplied as reported by RouterOS and may be strings or absent depending on the RouterOS version and device.

### `GET /api/router/interfaces`

Returns interface names, types, running/disabled states, byte and packet counters, and link-down counters where RouterOS supplies them.

### `GET /api/router/devices`

Combines entries already present in the RouterOS ARP and DHCP lease tables. Returns IP, MAC address, interface, optional hostname, source table, and lease status where available. This is passive table-based discovery: it does not scan every address in a subnet and cannot guarantee that silent or sleeping clients appear.

### `GET /api/router/diagnostics`

Returns:
- CPU and memory warnings when the reported values cross conservative thresholds.
- An informational finding for enabled interfaces not reporting a running state.
- A warning if no active, enabled default route is visible.
- Counts of interfaces, active default routes, ARP entries, and DHCP leases.

These checks are advisory. They are not active ping, DNS, throughput, packet-loss, or end-to-end Internet tests.

## Error behavior

- `401`: request token is missing or invalid.
- `503`: agent token or router connection settings are not configured.
- `502`: the agent could not read the router. Check private-LAN reachability, RouterOS API service settings, account policy, and credentials locally.

Raw library exceptions and credential values are not returned by the API.

## Safety boundary

This API intentionally exposes no write operations. It cannot change addresses, routes, firewall rules, queues, VLANs, wireless settings, or user accounts. Future write features must be separate, audited, explicitly approved, and protected by role-based authorization.

The prototype currently connects to RouterOS API using plaintext transport. Keep it on a trusted LAN or private VPN only. Do not publish this agent or RouterOS management ports directly to the Internet. A cloud-initiated secure remote-access design is not implemented yet.

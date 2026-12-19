# NETSORA AI — Local Network Agent

This directory contains the read-only MikroTik integration prototype (v0.2.0). It is designed for RouterOS 6.49 and 7 through the RouterOS API.

## Current status

- The agent can read router identity, RouterOS resource information, routerboard details, interface state/counters, IP addresses, default routes, ARP entry count, and DHCP lease count.
- The devices endpoint combines entries already visible in the router's ARP and DHCP tables. It is not an active subnet sweep and may not list sleeping or silent clients.
- It provides basic explainable diagnostics for high CPU, low memory, down interfaces, and missing active default routes.
- All current endpoints are read-only. No configuration changes, reboot, firewall edits, or traffic shaping commands are exposed.
- The agent is **not** a cloud connector. It has not been tested against the real school router and the public dashboard is not connected to it.
- Remote access is not implemented. Follow [Cloud Remote Access Architecture](../docs/cloud-remote-access.md) before designing any Internet-facing connectivity.

## Security — important

- Never expose RouterOS API (8728/8729), WinBox, SSH, WebFig, or this agent directly to the public Internet.
- Keep the agent bound to `127.0.0.1` for local development, or place it behind a correctly configured private VPN and firewall.
- Use a dedicated RouterOS account with only the minimum read permissions required.
- Use a long random `NETSORA_AGENT_TOKEN`; never commit real credentials, tokens, private keys, or `.env` files.
- The current RouterOS API connection uses plaintext transport (`use_ssl=False`). It is suitable only for a trusted private test network. Do not use it across an untrusted network.
- The browser dashboard does not send credentials to this agent.

## Run the local prototype

1. Install Python 3.10+.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and configure a strong random agent token plus a dedicated read-only router account.
4. Run: `uvicorn main:app --host 127.0.0.1 --port 8765`.

## API endpoints

All endpoints require `Authorization: Bearer <NETSORA_AGENT_TOKEN>`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Agent health and version |
| GET | `/api/router/overview` | Identity, resources, board and interface summary |
| GET | `/api/router/interfaces` | Interface state and byte/packet counters |
| GET | `/api/router/devices` | Devices visible in ARP and DHCP tables |
| GET | `/api/router/diagnostics` | Basic read-only findings and counts |

Interactive API documentation is available at `/docs` while the agent is running locally.

## Diagnostic limitations

The diagnostics endpoint analyzes values reported by the router. It does not actively test Internet reachability, run ping/traceroute, validate DNS resolution, measure WAN throughput, inspect switch topology, or prove that an interface is faulty. A finding is an indicator for an administrator to investigate, not an automatic repair.

See [the API contract](../docs/agent-api.md) and [the free-tier deployment plan](../docs/free-tier-deployment.md) for the next implementation stages.

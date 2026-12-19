# NETSORA AI — Local Network Agent

This directory contains the first read-only MikroTik integration prototype.

## Security model
- Run the agent on a trusted computer inside the school network, or on a host reachable only through a VPN.
- Do not expose RouterOS API (8728/8729) or this agent directly to the public internet.
- Use a dedicated MikroTik account with read-only policy only.
- Set a long random `NETSORA_AGENT_TOKEN`; never commit real credentials.
- The current browser dashboard is not connected to this agent yet. This service is a separate integration milestone.

## Supported router versions
The prototype uses the RouterOS binary API and is intended for RouterOS 6.49 and 7. Use API port 8728 only inside a trusted private network/VPN. TLS API on 8729 should be configured with certificate validation before production use.

## Run
1. Install Python 3.10+.
2. Create a virtual environment and install `requirements.txt`.
3. Copy `.env.example` to `.env` and set a strong token.
4. Set the router host, a dedicated read-only username and password.
5. Run: `uvicorn main:app --host 127.0.0.1 --port 8765`

The service binds to localhost by default. Do not change that to `0.0.0.0` unless access is protected by a properly configured VPN/firewall and TLS reverse proxy.

## Initial endpoints
- `GET /health` — agent health (token required).
- `GET /api/router/overview` — read-only identity, resource and interface overview (token required).

No endpoint in this prototype changes router configuration.

# NETSORA AI — Local Network Agent

This directory contains the first read-only MikroTik integration prototype. The approved product direction is now a cloud-managed platform with secure site-initiated connectivity, similar in user experience to a UniFi cloud dashboard.

## Important current status
The current agent is **not** a cloud connector and does not yet provide remote access. It has not been tested against a real school router. See [Cloud Remote Access Architecture](../docs/cloud-remote-access.md) for the approved target design and delivery phases.

## Security rules
- Do not expose RouterOS API (8728/8729), WinBox, SSH, WebFig, or this agent directly to the public internet.
- Use a dedicated MikroTik account with read-only policy for the prototype.
- Never commit real router credentials, tokens, private keys, or environment files.
- The current browser dashboard is not connected to this agent yet.
- Keep the prototype bound to localhost unless protected by a properly configured private VPN and firewall.

## Supported target versions
The prototype is intended for RouterOS 6.49 and 7 using the RouterOS API. The current prototype uses plaintext API transport and is suitable only for a trusted private test network. Production connectivity must use a properly secured tunnel or validated TLS channel.

## Run the local prototype
1. Install Python 3.10+.
2. Create a virtual environment and install `requirements.txt`.
3. Copy `.env.example` to `.env` and configure a strong random agent token plus a dedicated read-only router account.
4. Run: `uvicorn main:app --host 127.0.0.1 --port 8765`

## Current read-only endpoints
- `GET /health` — agent health (Bearer token required).
- `GET /api/router/overview` — read-only identity, resource and interface overview (Bearer token required).

No endpoint in this prototype changes router configuration.

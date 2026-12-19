# NETSORA AI — Cloud Remote Access Architecture

## Decision
NETSORA AI will use a cloud control plane and site-initiated secure connectivity. The school does not need an always-on desktop, and administrators can sign in from a phone or computer on any internet connection.

## Target topology

```text
Phone / Browser
      |
 HTTPS + MFA
      |
NETSORA AI Cloud Control Plane
      |
Authenticated, encrypted site tunnel / outbound agent channel
      |
School MikroTik (RouterOS 6.49 / 7)
```

## Connectivity model
- Prefer a site-to-cloud WireGuard tunnel when the site's router/network can establish it reliably. The cloud endpoint is reachable; the school initiates the tunnel outbound.
- Where RouterOS version, topology, or deployment constraints make that unsuitable, use a small NETSORA connector/agent that makes an outbound TLS connection to the cloud and maintains a persistent authenticated channel. It must reconnect automatically after interruption.
- Never expose WinBox, SSH, WebFig, or RouterOS API ports directly to the public internet.
- Do not depend on a school PC being powered on 24/7. A connector is only needed for deployments where the router cannot safely establish the tunnel itself; it can run on a small always-on appliance.

## Security requirements
1. Unique device identity and per-site enrollment token; enrollment tokens are single-use and revocable.
2. TLS for all cloud traffic; WireGuard encryption for site tunnels.
3. MFA for administrator accounts, secure sessions, and role-based access control.
4. Roles: Owner (full administration), Network Admin (approved operational actions), Operator (limited actions), Viewer (read-only).
5. Store router credentials only in a secrets vault or locally on the site connector; encrypt at rest and never log credentials or tokens.
6. Read-only monitoring is the default. Any configuration-changing operation must show a proposed diff, require explicit approval, record an audit event, and support rollback where possible.
7. Per-site isolation, rate limits, audit logs, revocation, and health monitoring are mandatory before production.

## Delivery phases
- Phase 1: cloud-ready architecture and secure enrollment design; keep current MikroTik prototype read-only.
- Phase 2: implement and test outbound connectivity and device identity in a controlled lab.
- Phase 3: cloud API, account login, MFA, roles, site/device registry, and live status.
- Phase 4: telemetry, alerts, diagnostics, and multi-site dashboard.
- Phase 5: approved remote configuration actions, backups, change history, and rollback.
- Phase 6: Android app using the same cloud API and security model.

## Current implementation status
The repository currently contains a read-only local MikroTik API prototype only. It is not yet connected to a cloud service, has no deployed cloud endpoint, no WireGuard provisioning, no user authentication/RBAC, and has not been tested against a real school router. Do not describe remote access as operational until these pieces are implemented and security-tested.

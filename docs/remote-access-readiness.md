# NETSORA AI — Remote Access Implementation Readiness

**Status: design and readiness checklist only. Remote access is not enabled.**

This document prevents a dangerous shortcut: the public dashboard must not be allowed to send router credentials to an unauthenticated public relay, and the local Agent must not be exposed by opening its port.

## What exists today

- GitHub Pages serves the static dashboard.
- The Python Agent binds to `127.0.0.1:8765` and checks local Host and browser Origin headers.
- RouterOS, UniFi, and SNMPv3 adapters are read-only local Agent endpoints.
- The dashboard currently hard-codes the Agent URL to `http://127.0.0.1:8765`.
- There is no cloud API, site enrollment, authenticated relay, user login/MFA, remote Agent URL setting, or end-to-end remote test.
- The Android app is a WebView wrapper and does not contain a secure remote connector.

## Why a tunnel alone is not enough

An encrypted tunnel protects traffic in transit, but it does not provide NETSORA user authentication, site-level authorization, credential protection, audit history, or safe request routing by itself. A remote implementation must have both private connectivity and application-layer identity/authorization.

## Recommended staged architecture

### Stage A — one-site lab, no router changes

1. Keep the Agent bound to loopback.
2. Place a private-network connector on the same trusted host as the Agent. The connector must expose only the Agent's explicitly approved API paths to authenticated peers.
3. Enroll the school connector and the administrator's phone as separate identities in a private encrypted network.
4. Confirm that the phone can reach only the enrolled school's connector, not arbitrary LAN addresses or other sites.
5. Test from mobile data with Wi-Fi disabled. Confirm that access fails after device revocation and that no public port-forwarding rule exists.

A product such as a WireGuard-based managed private network may be evaluated for this stage. Confirm current plan eligibility and school/commercial-use terms before relying on a free tier. Do not treat a product name as proof that the deployment is configured securely.

### Stage B — NETSORA application security

Before allowing dashboard/API traffic from a remote phone, implement:

- One-time, short-lived, single-use enrollment codes.
- Unique connector and phone identities, with revocation.
- TLS and authenticated requests; no shared hard-coded token in JavaScript or GitHub Pages.
- Per-site authorization and a strict API route allowlist.
- Request size/time limits, replay resistance, and rate limiting.
- Credential handling that keeps router passwords on the trusted site side and never logs them.
- Audit events that record who accessed which site and when, without recording secrets.
- Read-only permissions by default. Configuration changes remain disabled until a separate approval and audit design is complete.

### Stage C — router transport differences

- RouterOS 7 supports WireGuard and can be evaluated as a site peer after a lab configuration and firewall review.
- RouterOS 6.49 does not provide the RouterOS 7 WireGuard feature. Evaluate IPsec or a site-side connector as a separate design; do not reuse RouterOS 7 instructions.
- Never expose WinBox (8291), SSH (22), WebFig (80/443), RouterOS API (8728), or API-SSL (8729) directly to the public internet.
- Do not change the school's live router until a backup, rollback plan, and maintenance window are available.

## Acceptance tests before declaring remote access ready

- [ ] Connector starts with the host and reconnects after network interruption.
- [ ] Phone can connect from an unrelated external network.
- [ ] Phone cannot connect before enrollment/authentication.
- [ ] Revoked phone and revoked connector are denied.
- [ ] A site identity cannot access another site's inventory.
- [ ] Unauthenticated requests and unapproved paths are rejected.
- [ ] Router credentials and enrollment secrets do not appear in browser storage, logs, URLs, or Git history.
- [ ] No inbound public port-forwarding is required at the school.
- [ ] RouterOS 6.49 and RouterOS 7 paths are tested separately on lab devices.
- [ ] Android app and browser dashboard both pass the same authorization tests.
- [ ] Read-only inventory is verified against actual hardware; CI unit tests alone are not hardware certification.

## Current decision

Do not add a generic remote URL field to the public dashboard yet. A URL field without authenticated pairing and server-side authorization would create a credential-forwarding risk and could let the dashboard call an untrusted endpoint. Implement the connector identity and authenticated API first, then add the remote connection UI and Android integration.

## What is needed for the first real external test

A school-side host that can stay powered on during the test, an administrator phone with the private-network client, and an approved private-network account. No router password, cloud password, card number, or private key should be sent in chat. If the deployment must be zero-cost, verify the provider's current eligibility and terms before enrolling a school environment.

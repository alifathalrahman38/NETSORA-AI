# NETSORA AI — Zero-Budget Cloud Deployment Plan

## Goal
Provide remote access to the NETSORA AI dashboard from any network without requiring a school desktop to remain powered on and without a paid VPS subscription.

## Free-first deployment
1. Keep the static dashboard on GitHub Pages during development. GitHub Pages serves static files; it is not the backend or a secure SaaS hosting platform.
2. Evaluate Oracle Cloud Infrastructure Always Free compute for the cloud control plane. Use only resources explicitly marked Always Free in the account console. Oracle states that Always Free compute resources are available for the life of the account, subject to eligibility, quotas, regional capacity, and usage policies. Account signup may require a payment card for verification; do not proceed if the user cannot satisfy signup requirements or if the console proposes paid resources.
3. Use a cloud VM as the WireGuard hub for RouterOS 7 sites. The school router initiates an outbound tunnel; no public WinBox/API ports are opened.
4. RouterOS 6.49 does not include native WireGuard. For 6.49 deployments, evaluate a supported IPsec-based site tunnel or a local connector that makes outbound authenticated TLS connections. Do not assume RouterOS 6.49 can use the RouterOS 7 WireGuard configuration.
5. Keep the local MikroTik agent read-only until device identity, transport security, authentication, and audit logging are implemented.

## Important limitations
- A free-tier VM is not a contractual uptime guarantee. Free capacity can be unavailable, and Oracle may reclaim idle Always Free compute under its policies. Monitor the instance and keep encrypted backups of configuration.
- GitHub Pages is static hosting only and must not receive router passwords, API tokens, or sensitive network data.
- Cloudflare Tunnel is available on its plans but requires a connector process running somewhere inside the network; it does not eliminate the need for an always-on endpoint by itself. It is not the preferred direct MikroTik-to-cloud tunnel for this design.
- No cloud service, tunnel, or live remote router connection has been provisioned by this documentation change.

## Cost safety checklist
- Select only products labelled Always Free.
- Do not upgrade to Pay As You Go or enable paid add-ons.
- Set budgets/usage alerts where available, but note alerts are not necessarily hard spending caps.
- Never enter payment details into a third-party page or share account credentials in chat.
- If free compute is unavailable, continue building and testing locally/GitHub Pages until capacity is available; do not silently switch to a paid service.

## Next implementation sequence
1. Confirm whether the user can create an Oracle Cloud Free Tier account and whether a valid card is available for any required identity verification. No card details should be shared in chat.
2. Provision one Always Free eligible VM only after checking the exact resource cost shows zero.
3. Harden the VM (SSH keys, firewall, updates, least privilege).
4. Deploy WireGuard hub and cloud API with TLS, MFA, role-based access, per-site enrollment, and audit logs.
5. Configure one lab MikroTik RouterOS 7 as a WireGuard peer and verify read-only telemetry.
6. Design and test a separate secure IPsec/connector path for RouterOS 6.49.
7. Connect the dashboard only after API authentication and authorization are in place.

## Status
This is an implementation plan, not a deployed service. Do not claim 24/7 production availability or remote control until the VM, VPN, API, authentication, and security tests are complete.

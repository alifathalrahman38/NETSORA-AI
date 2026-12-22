# NETSORA AI — Local Agent Security

## Current connection model

- The discovery Agent binds to `127.0.0.1:8765` only. It is not a LAN server and must not be published through router port forwarding.
- The Agent rejects unexpected HTTP `Host` headers to reduce DNS-rebinding exposure.
- State-changing HTTP methods (POST) require an `Origin` matching the configured NETSORA UI allowlist. CORS preflight is restricted to the same allowlist.
- The browser UI currently uses the GitHub Pages origin `https://alifathalrahman38.github.io`; local development origins are explicitly listed in `agent/netsora_agent.py`.
- MikroTik inventory uses API-SSL on TCP 8729 and read-only print commands. Do not enable or expose plaintext API TCP 8728 to the public Internet.
- Router credentials are submitted to the local Agent for the connection request and are not written to browser localStorage by the inventory flow. The UI clears the password field after an attempt.

## Remote access status

Remote access is **not implemented or enabled**. The Agent capability endpoint deliberately reports `remote_access.enabled=false`. GitHub Pages is only a static UI; it is not a secure relay and cannot reach a private school LAN by itself.

Do not solve this by forwarding ports 8729, 8765, WinBox 8291, SSH, or camera/NVR ports from the school router.

## Safe implementation sequence

1. Keep the Agent local-only and validate local discovery and RouterOS API-SSL against real hardware.
2. Add a separately authenticated tunnel (WireGuard or a managed private overlay) between the school Agent host and the administrator's phone/computer. Use per-device keys, revocation, and least-privilege access.
3. Restrict tunnel routes to the school management subnet and required Agent endpoint; do not route all school traffic through the tunnel.
4. Add explicit device pairing, short-lived sessions, audit records, and a visible disconnect/revoke control before advertising remote access in the UI.
5. Test from an external mobile network and verify that no RouterOS or Agent management port is publicly reachable.

## Current limitations

- The Agent must run on a computer inside the school network for full multi-source inventory.
- The Android APK is currently a WebView shell with native local discovery; it does not host the Python Agent.
- A VPN/tunnel, pairing service, production authentication, and external-network test are still required for remote access.


## Credential vault and approved management policy (2.6)

### Credential storage
- Android stores saved device credentials as AES-256-GCM ciphertext in app-private storage. The encryption key is generated in Android Keystore and is non-exportable; the app requests a fresh randomized IV for each encryption.
- The native bridge exposes save, load, existence and delete operations for a credential record ID. The dashboard must never place credentials in GitHub, exported inventory backups, analytics, URLs or diagnostic logs.
- Android app backup remains disabled. Uninstalling the app removes the app-private vault; loss or invalidation of the Keystore key makes ciphertext unreadable.
- The local Python Agent continues to accept credentials only for a connection request/session and does not persist them. A future Windows vault must use Windows DPAPI/Credential Manager before desktop credential persistence is enabled.
- SNMPv2c community strings are sensitive credentials. Prefer SNMPv3 authPriv; use v2c only on a trusted management LAN.

### Permission levels
1. **Discovery / monitoring:** read-only by default, including SNMP GET/WALK and inventory APIs.
2. **Management:** enabled only for an adapter that explicitly advertises a tested write capability and a device account with the required least-privilege rights.
3. **Approval:** every state-changing operation requires a user-visible proposal showing target, exact changes, impact and available rollback. No AI recommendation may execute by itself.
4. **Verification:** after approval and execution, re-read the affected settings and report success, partial success or failure. Never claim a change succeeded without verification.
5. **Audit:** record action metadata and result without passwords, tokens, community strings or other secrets.

### Important implementation boundary
The Android encrypted vault is implemented, but the dashboard's device-credential save/load workflow and Windows credential vault still need integration. RouterOS and UniFi adapters remain read-only in this build; no write command is exposed yet. SNMPv2c/v3 remain read-only by protocol policy. Management is therefore **not yet available**, and must not be advertised as active until connector-specific write operations, approval UI, rollback and real-device tests pass.

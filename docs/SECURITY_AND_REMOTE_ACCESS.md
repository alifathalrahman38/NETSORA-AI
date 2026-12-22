# NETSORA AI — Security, Credentials and Management

## Network exposure
- NETSORA Local Agent binds to `127.0.0.1:8765` only. It is not a LAN server or cloud relay.
- The Agent validates localhost Host headers and allows state-changing browser requests only from trusted NETSORA UI Origins.
- Do not forward ports 8765, 8729, WinBox 8291, SSH, camera/NVR management ports, or expose the Agent to the public Internet.
- Remote access remains disabled. GitHub Pages is a static UI and cannot reach a private school LAN by itself.

## Credential protection
- Android credentials are stored as AES-256-GCM ciphertext in app-private storage. The AES key is generated and held by Android Keystore and is non-exportable. Every save uses a randomized IV.
- Android offers save, restore and delete controls for RouterOS, UniFi and SNMP credentials. Android backup is disabled; uninstalling the app removes its app-private data.
- Windows uses DPAPI CurrentUser in the local Agent. Encrypted records are stored under the signed-in user's LocalAppData. The vault file contains ciphertext, not plaintext credentials.
- Windows vault endpoints are POST `/credentials/save`, `/credentials/load`, and `/credentials/delete`. They require a trusted UI Origin, localhost Host and bounded record identifiers/payloads.
- Credentials are not included in inventory exports, Git commits, audit logs or diagnostic output. Never paste real credentials into chat, issue reports or screenshots.
- The Agent uses request-scoped credentials for RouterOS, UniFi and SNMP API sessions; it does not persist those connection credentials outside the dedicated Windows vault.
- Prefer SNMPv3 authPriv. SNMPv2c community strings are not encrypted in transit and should be limited to a trusted management LAN with a dedicated read-only community.

## Connector permissions
- Discovery, monitoring, RouterOS inventory, UniFi inventory, and SNMPv2c/v3 inventory remain read-only by default.
- RouterOS has two separate, narrowly allowlisted write operations: change the system identity label and update an interface comment.
- No management action is supported for UniFi, SNMP, carrier gateways, camera/NVR systems, servers, switches, attendance devices or other vendor profiles in this release.
- A vendor profile, protocol label or matching OUI is not proof that a particular model/firmware exposes a capability.

## RouterOS management approval flow
- The Android application has a native API-SSL client that connects directly to a private IPv4 RouterOS target on TCP 8729. The Windows dashboard uses the loopback Agent.
- TLS certificate and hostname validation are enabled. The application does not silently accept self-signed or mismatched certificates. A trusted certificate matching the router address is required.
- The operator first requests a preview. NETSORA reads the current value and displays the exact before/after change and the previous value for rollback. Preview alone performs no write.
- Proposals expire after 180 seconds, are single-use, and are bound to the original router and account. The current value is read again immediately before execution; a stale preview is rejected.
- Execution requires a separate explicit approval click in the dashboard. The resulting value is re-read to verify the change.
- If verification fails, NETSORA attempts to restore the previous value and verifies the rollback. If the rollback cannot be confirmed, the application reports that the operator must inspect the router manually.
- Audit records contain only target, action, timestamp and result metadata; never store passwords, community strings, approval tokens or session secrets.

## Important limitations and validation
- These initial RouterOS write operations have passed automated unit/contract tests, but have not yet been field-certified against the school's physical RB3011 or every RouterOS 6.49/7 release. Start with a test router and a least-privilege account.
- RouterOS API-SSL read/management on Android requires network reachability and a certificate trusted by Android whose identity matches the router IP. If certificate verification fails, NETSORA refuses the connection.
- The Android APK does not host the Python Agent. Android performs its built-in local Wi-Fi discovery and direct RouterOS operations; the full multi-source Agent inventory and chunked large-scope scans still require the Windows/Linux Agent running on a computer inside the target network.
- A secure phone-to-school remote pairing/tunnel is not implemented. For out-of-network monitoring, keep the Agent private and use a separately secured private network with explicit device enrollment, revocation, least-privilege routes and external-network testing before enabling remote access.
- Unit tests and successful CI builds do not prove hardware interoperability. Validate the exact model, firmware, permissions, certificate, operations and rollback behavior against real devices before production use.

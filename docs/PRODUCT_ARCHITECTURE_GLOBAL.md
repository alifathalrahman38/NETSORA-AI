# NETSORA AI — Global Product Architecture

## Product promise

NETSORA AI is a vendor-neutral network operations platform. It discovers, inventories, monitors and diagnoses authorized IP networks. It reports evidence and confidence; it never fabricates a device model, topology edge, metric or diagnosis.

## Product principles

1. **Vendor neutral:** capability adapters, not vendor-specific assumptions. RouterOS, UniFi, SNMP, ONVIF/SSDP, standard IP services and future controller APIs are independent adapters.
2. **Evidence first:** every discovered field carries its source, timestamp and confidence. Unknown remains unknown. Conflicting observations remain visible.
3. **Read-only by default:** discovery and diagnostics do not modify network devices. Management requires a separate preview, explicit approval, scoped permission, audit record, post-write verification and rollback plan.
4. **Distributed scale:** mobile is a field console, not a million-host scanner. Site Agents perform bounded, chunked jobs near the network; a future coordinator aggregates results across sites.
5. **Secure by design:** no public exposure of router or Agent management ports. Remote access must use authenticated, encrypted, outbound-established pairing/tunnel sessions, short-lived authorization and revocation.
6. **Honest status:** distinguish tested, implemented, experimental, unavailable and unsupported capabilities. A successful CI build is not proof of hardware interoperability.

## Reference architecture

- **Android / Windows console:** dashboard, inventory, topology, alerts, diagnostics, approvals and reports.
- **Site Agent:** local discovery, protocol adapters, scheduled monitoring, bounded work queues and encrypted local credential storage.
- **Adapter layer:** common interfaces for discovery, identity, telemetry and optional management. Each adapter declares capabilities and limitations per model/firmware.
- **Evidence and inventory service:** deduplicates observations using stable identifiers where available; preserves history and provenance.
- **Rules and AI diagnosis:** deterministic safety/rule checks first; AI summarizes evidence, ranks likely causes and proposes reversible next steps. AI cannot execute commands.
- **Future multi-site coordinator:** encrypted agent enrollment, tenant/site boundaries, health heartbeats, event forwarding and role-based access.

## Discovery and identity model

Use multiple independent signals where available: ARP/neighbor tables, DHCP leases, LLDP/CDP, SNMP system OIDs, controller APIs, DNS/DHCP names, ONVIF/SSDP and bounded service probes. Active probes must be rate-limited, timeout-bounded and restricted to explicitly authorized CIDRs.

A device record should preserve:
- stable ID and observed IP/MAC (when legitimately visible);
- vendor, model, firmware and role as separate fields;
- evidence source, observation time and confidence per field;
- interfaces, links and parent relationships only when directly observed;
- reachability state separately from service availability;
- first-seen / last-seen timestamps and change history.

Never infer that an ICMP timeout means a device is offline. Never infer exact model from an OUI alone. Attendance/fingerprint devices remain candidate classifications until confirmed by protocol or operator.

## Scale and performance

- Split authorized ranges into bounded chunks; enforce concurrency, rate and timeout limits.
- Support cancellation, resumable jobs, progress reporting and partial results.
- Use multiple Agents for separate routed VLANs/sites; aggregate results centrally.
- Do not promise a fixed maximum host count independent of hardware, topology and policy.
- Keep phone-side discovery small and platform-permission-aware.

## Monitoring and diagnostics

Collect only metrics exposed by the target or an authorized controller. Track availability, latency, packet loss, interface counters, resource utilization, Wi-Fi/AP client health and WAN quality when available. Preserve metric units, sampling interval and source.

Speed tests are on-demand and must identify the test endpoint and device running the test. Ping and traceroute results are path observations, not proof of root cause.

## AI diagnosis contract

Every diagnosis must contain:
- observed facts and their sources;
- likely cause(s), confidence and alternative explanations;
- impact and affected assets;
- safe verification steps;
- proposed remediation with risk and rollback;
- a clear statement when evidence is insufficient.

AI output is advisory. It cannot change configuration, run shell commands or widen scan scope.

## Security baseline

- TLS with certificate validation for management protocols.
- Android Keystore / Windows DPAPI or equivalent OS-backed secret storage.
- Least-privilege protocol accounts; read-only credentials wherever possible.
- No secrets in logs, exports, source control or telemetry.
- Agent binds to loopback/local interfaces by default; firewall rules are explicit.
- Remote access is disabled until secure enrollment, identity, revocation and threat-model tests exist.
- Append-only audit trail for approvals and management actions.

## Global readiness gates

A capability is production-ready only after:
1. unit and safety tests;
2. protocol fixture tests;
3. integration test against a real representative device and firmware;
4. negative tests (bad credentials, timeout, TLS failure, partial response);
5. resource/rate-limit and cancellation tests;
6. security review and clear operator documentation.

## Delivery roadmap

### Foundation
- Stabilize Android discovery and scan-result rendering.
- Validate Agent pairing on the same LAN and real device inventory.
- Add regression tests for null/empty/partial scan results and Android permission denial.

### Multi-vendor coverage
- Expand standards-based SNMP profiles and LLDP neighbor mapping.
- Add capability-tested profiles for additional router, switch, firewall, AP and camera ecosystems.
- Publish a compatibility matrix by exact model, firmware and supported read operations.

### Operations intelligence
- Historical monitoring, baselines, alert rules, WAN quality trends and topology change detection.
- Evidence-grounded AI diagnosis and exportable incident reports.

### Multi-site platform
- Secure Agent enrollment, outbound encrypted connectivity, tenant/site roles, remote alerts and revocation.
- Scale testing with multiple Agents and representative large networks.

## Current boundary

The current repository contains an Android console, a Windows/local Agent, discovery and selected vendor integrations. Full multi-site remote access, universal model-level compatibility and million-address scans from the phone are not claims of the current build. Those require the architecture and validation gates above.

# NETSORA AI — Universal Connector Architecture

Status: main-release architecture baseline
Scope: vendor-neutral networks, devices, controllers, servers and infrastructure.

## Product rule

Protocol support is not equivalent to complete model support. A protocol may be present while a device, firmware, permission set, enabled service, or vendor implementation exposes only part of its capabilities. NETSORA must report observed capabilities per target and must never infer unsupported functions from a protocol label or vendor name.

## Layered architecture

1. **Discovery** — bounded local IPv4 discovery, ARP/neighbor observations, ICMP/TCP reachability hints, DNS/mDNS, SSDP and ONVIF announcements. Discovery results are observations, not guaranteed complete inventories.
2. **Identity and evidence** — normalize IP/MAC/hostname/vendor/model/type, retain source and timestamp, preserve conflicts, and attach confidence plus evidence. Unknown values stay unknown.
3. **Protocol clients** — isolated, read-only implementations for standards such as SNMP, LLDP, CDP, ONVIF and service discovery. A protocol client exposes only operations implemented and verified for the current release.
4. **Vendor adapters** — optional authenticated connectors for vendor/controller APIs. Each adapter declares supported products/firmware ranges, transports, credential requirements, permissions and operations.
5. **Capability resolver** — combines discovery evidence, protocol responses, adapter metadata and permission checks into per-device capability states.
6. **Unified inventory and topology** — merge observations without discarding their sources. Physical links are shown only when supported by LLDP/CDP/MNDP or controller/switch data; otherwise show logical grouping or an unverified relationship.
7. **Monitoring and diagnosis** — collect only metrics exposed by a working connector. AI diagnosis cites the measurements and confidence; absence of data is not treated as a healthy state.
8. **Safe actions** — inventory connectors remain read-only by default. The initial RouterOS management adapter exposes only identity rename and interface-comment changes; each change requires a time-limited preview, explicit operator approval, verification and best-effort rollback. Every additional vendor/action needs its own allowlisted connector and tests.

## Capability states

Every device capability is represented by one of these states:

- **verified_available** — the current device answered a supported operation and the capability was confirmed.
- **available_with_permissions** — connector exists, but required credentials/role/permission are missing.
- **unsupported_by_model_or_firmware** — evidence confirms this model/firmware does not expose the operation.
- **not_exposed** — the tested interface did not expose the capability; this is not proof that no alternative exists.
- **connector_not_implemented** — a vendor/profile is recognized but no working connector exists.
- **not_tested** — no real device validation has been performed.
- **temporarily_unreachable** — target could not be reached; do not label its capability unsupported.
- **unknown** — evidence is insufficient.

Each state should include source, observed_at, connector/protocol version, target model/firmware when known, and a short reason. Never show a profile catalogue entry as an operational connector.

## Adapter contract

Each adapter must declare:
- stable adapter ID and display name;
- vendor and device categories;
- supported model/firmware ranges (or explicitly unknown);
- transport and protocol/security requirements;
- operations and fields it can actually return;
- required credential fields and minimum permission role;
- read-only/write classification;
- implementation and test status;
- timeout, retry and rate limits.

Adapter registration is trusted application code only. Never dynamically import a module based on network-provided data. Credentials are request-scoped, redacted from logs, and never committed to source control.

## Capability resolution order

1. Identify target from direct evidence; keep tentative fingerprints separate.
2. Determine reachability independently from management capability.
3. Check protocol/service availability.
4. If authorized credentials are supplied, authenticate using the connector's documented secure transport.
5. Query only allowlisted read operations.
6. Validate response shape and model/firmware applicability.
7. Publish only fields returned by the target; retain source and evidence.
8. Mark untested or unavailable functions explicitly; do not substitute assumptions.

## Connector acceptance tests

A connector is not release-ready merely because it imports or passes mocked unit tests. It must pass:

- unit tests for parsing, normalization, errors, redaction and bounds;
- protocol/contract tests with captured fixtures;
- negative tests for wrong credentials, insufficient roles, unsupported firmware, timeouts, malformed responses and unavailable services;
- security tests proving read-only behavior and no credential leakage;
- integration tests against at least one real supported device/model/firmware combination;
- compatibility tests for every model/firmware range claimed as supported;
- regression tests for the common inventory schema and capability-state reporting.

A real-device test record must identify model, firmware, protocol/connector version, permissions used, test date, operations checked, expected/actual fields, and pass/fail. Do not generalize one model's success to every model from that vendor.

## Current repository baseline (must be rechecked as code changes)

The current Agent documents working read-only integrations for RouterOS API-SSL, UniFi Network API, generic SNMPv3 inventory, ONVIF discovery and SSDP discovery. Other vendor entries are capability/fingerprint profiles unless an executable adapter and corresponding tests exist. Android local discovery and the local Python Agent have different visibility and permissions; a phone scan is not equivalent to an Agent with controller/SNMP credentials.

Remote access is not part of this baseline. Do not expose the Agent or management APIs to the public internet. Any future remote mode requires a separately reviewed encrypted, authenticated private connection, pairing/revocation and external-network security tests.

## Release gate

NETSORA AI must not be called universally compatible or field-ready until the actual connectors pass their stated real-device test matrix. CI success proves only the automated checks that ran; it does not prove hardware compatibility or complete discovery.

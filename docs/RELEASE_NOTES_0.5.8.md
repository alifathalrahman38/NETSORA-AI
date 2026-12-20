# NETSORA AI 0.5.8 — Release Notes

## School-scale device monitoring
- Dashboard monitoring now supports up to 2,046 registered IPv4 addresses per refresh, matching the supported /21 discovery ceiling.
- Targets are processed in sequential batches of 100 to preserve the Agent API's per-request safety limit.
- The dashboard displays batch progress and percentage while monitoring is running.
- Successful batches are retained if a later batch fails; the status message identifies the failed batch and the number of completed checks.
- The Agent's per-request limit remains 100 private IPv4 addresses. No wider network access or relaxed Agent validation was introduced.

## Device status history
- The first successful monitoring observation now creates a baseline history event for the device.
- Subsequent online/offline state transitions are recorded with timestamps.
- Existing device history remains bounded to the latest 30 events per record.

## Release alignment
- Dashboard, Agent and Android native bridge: 0.5.8.
- Android versionCode: 15.
- PWA manifest: 0.5.8.
- Service worker cache key: netsora-shell-v8.

## Release-readiness hardening
- Added 50 automated release-readiness contracts covering version alignment, Android configuration, Agent network boundaries, read-only controller adapters, inventory identity handling, dashboard safeguards and CI wiring.
- The 50-contract gate runs in the release-metadata job before Android and Windows packaging.
- The check is static and complements, but does not replace, runtime tests and authorized physical-network validation.

## Verification and limitations
- CI checks dashboard JavaScript syntax, service worker syntax, dashboard control/safety contracts, release metadata and Agent tests.
- Monitoring uses ICMP/Ping; a device that does not respond may still be online when ICMP is blocked.
- This release does not enable remote access or write operations against managed network equipment.
- A signed Google Play AAB still requires protected signing secrets.
- Physical school router, switch, NVR and attendance device integration still requires a controlled field test.

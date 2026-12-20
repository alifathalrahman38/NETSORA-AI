# NETSORA AI 0.5.5 — Release Notes

## Dashboard and inventory
- UDM-aligned inventory and topology styles are included in the document stylesheet.
- Added CSV export alongside JSON inventory export.
- Improved duplicate matching using normalized valid MAC addresses and IP fallback.
- Preserve first-seen and last-seen timestamps, source labels, discovery evidence, and discovered ports.
- Added confirmation before deleting a device from local inventory.
- Added confidence and last-seen information to device details.
- Split operations counters into responding, not responding, and not yet checked.

## Local Agent and safety
- Agent and Android package version: 0.5.5 (Android versionCode 12).
- Health endpoint reports Agent uptime.
- Capabilities endpoint reports bounded discovery and monitoring limits.
- Reject loopback and link-local ranges for discovery and monitoring.
- Vendor adapters remain read-only. Remote access remains disabled.

## CI
- Preserve queued workflow runs during rapid commits.
- Agent unit tests cover loopback, link-local, IPv6, and scan limits.
- Dashboard JavaScript syntax validation is included in the workflow.

## Important
A successful build does not certify the application against physical school equipment. RouterOS, UniFi, SNMPv3, NVR, and attendance-device integration still require a controlled field test using read-only credentials. Android Play Store AAB signing requires protected signing secrets.

# NETSORA AI 0.5.5 — Release Notes

## Dashboard and inventory
- Moved the UDM-aligned inventory and topology styles into the document stylesheet so the browser applies them.
- Added CSV export alongside the existing JSON inventory export.
- Improved duplicate matching: normalize valid MAC addresses and fall back to IP when MAC is absent.
- Preserve first-seen timestamps and update last-seen timestamps on each merge.
- Merge source labels, discovery evidence, and discovered ports rather than replacing earlier observations.
- Added confirmation before deleting a device from the local inventory.
- Expanded device details with confidence and last-seen information.
- Split operations counters into responding, not responding, and not yet checked.
- Added responsive layout rules for the five operations counters.

## Local Agent and safety
- Agent and Android package version: 0.5.5 (Android versionCode 12).
- Health endpoint reports Agent uptime.
- Capabilities endpoint reports bounded discovery, monitoring, and inventory limits.
- Reject loopback and link-local ranges for discovery and monitoring, in addition to public and other invalid targets.
- Vendor adapters remain read-only. Remote access remains disabled until authenticated pairing and an encrypted private channel are implemented.

## CI
- Preserve queued workflow runs during rapid commits instead of cancelling in-progress release builds.
- Agent unit tests include additional loopback, link-local, IPv6, and limit checks.
- Dashboard JavaScript syntax validation is included in the workflow.

## Important
A successful build does not certify the application against physical school equipment. RouterOS, UniFi, SNMPv3, NVR, and attendance-device integration still require a controlled field test using read-only credentials. The Windows desktop package is still a local launcher, not a fully embedded standalone management client. Android release signing and the Play Store AAB require a protected signing key and configured release secrets.

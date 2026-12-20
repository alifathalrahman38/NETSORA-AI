# NETSORA AI 0.5.7 — Release Notes

## Inventory backup and recovery
- Added JSON inventory restore from the dashboard.
- Supports NETSORA JSON exports and raw asset arrays.
- Validates file size (10 MB maximum), record count (20,000 maximum), and usable device identity fields.
- Requires confirmation and merges imported records without deleting existing inventory.
- Reports invalid or unsupported backup files without changing the inventory.

## Device identity and storage reliability
- Detects a reused private IP address associated with a different valid MAC.
- Keeps the two device identities separate and flags both records for operator review.
- Source inventory cache parsing now rejects arrays and malformed non-object values.
- Limits each source cache to 5,000 rows before sending a merge request.
- Continues the live inventory merge if browser storage is full or unavailable.
- CSV export neutralizes spreadsheet formula prefixes to reduce CSV formula injection risk.
- JSON restore accepts only an allowlist of device fields, rejects a mismatched app identity and refuses newer unsupported schema versions.
- JSON export includes app version and backup creation timestamp.
- Inventory filters now include attendance/biometric devices, printers and records with identity/data conflicts.
- Network operations summary includes attendance and printer categories.
- Device inventory now renders 50 records per page with previous/next navigation, reducing DOM work on school-scale networks with 1,000+ devices.

## Release alignment
- Dashboard, Agent and Android native bridge: 0.5.7.
- Android versionCode: 14.
- PWA manifest: 0.5.7.
- Service worker cache key: netsora-shell-v7.

## Verification and limitations
- CI checks dashboard JavaScript syntax, service worker syntax, dashboard control/safety contracts, release metadata and Agent tests.
- Agent registry rejects documentation, benchmarking and shared CGNAT IPv4 ranges from device identities.
- Android APK is a debug build for installation/testing, not a signed Google Play release.
- A signed Google Play AAB still requires protected signing secrets.
- Remote access remains disabled.
- No physical school router, switch, NVR or attendance device is certified by a CI build.

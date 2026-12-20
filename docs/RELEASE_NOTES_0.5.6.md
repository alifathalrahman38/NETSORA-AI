# NETSORA AI 0.5.6 — Release Notes

## Device inventory and dashboard
- Added device-category filters for routers, switches, access points, cameras/NVR, servers and endpoints.
- Added sorting by last seen, oldest observation, name and confidence.
- Added one-click reset for inventory filters.
- Improved inventory parsing so malformed local storage does not break the dashboard.
- Added a clear storage-quota error instead of silently losing inventory updates.
- Match inventory by valid MAC first, then IP only when the MAC identities do not conflict.
- Avoid merging two different devices that reuse the same IP with different valid MAC addresses.
- Preserve the highest observed classification confidence across merges.
- Preserve discovery sources, evidence and open ports.
- Keep discovered port values within the valid TCP/UDP port range.
- Record changes to device name, type, vendor, model, version, VLAN and switch port.
- Keep a bounded 30-event device history.
- Validate traffic history samples before storing or drawing them.
- Added quick-copy controls for device IP and MAC.
- Added a shortcut from the map inspector to the matching inventory record.
- Show source and conflict counts in device details.
- Added responsive inventory filter layout for mobile and desktop.

## Local Agent security
- Agent version 0.5.6.
- JSON responses include no-store, nosniff and no-referrer headers.
- POST requests require Content-Length and reject negative or oversized lengths.
- Reject incomplete request bodies and JSON payloads that are not objects.
- Handle invalid UTF-8 request bodies as client errors.
- Inventory registry rejects special-use IPv4 addresses as device identities.
- A reused IP with a different valid MAC is kept as a separate device identity.

## Android
- Android versionName 0.5.6, versionCode 13.
- Native bridge version aligned with Agent and dashboard.
- Disable WebView geolocation and require user gesture for media playback.
- Hide WebView scrollbars for a cleaner app shell.
- Handle unavailable external URL handlers safely.
- Add WebView pause/resume and orderly destruction, including removal of the JavaScript bridge.

## CI and release consistency
- Added a script that checks Agent, Android Gradle, native bridge, dashboard and test versions.
- Android APK, Windows package and Play bundle jobs depend on the release metadata gate.
- Workflow triggers include release notes and scripts.

## Release limitations
- The CI debug APK is for testing and is not a signed Google Play release.
- A signed Play Store AAB still requires protected signing secrets.
- Remote access remains disabled; do not expose the local Agent port to the internet.
- Hardware-level validation on the actual school network is still required for RouterOS, UniFi, SNMPv3, cameras/NVR and attendance devices.

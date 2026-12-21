# NETSORA AI 0.5.10

## Android discovery hardening

- Prevent overlapping Android subnet scans.
- Reduce TCP service-probe connection timeout to 120 ms.
- Report scanned and total address counts plus scan duration in native results.
- Guard JavaScript callbacks when the Android WebView is being destroyed.
- Keep partial-scan status explicit; a partial result is not reported as complete.
- Align Agent, Android, PWA and dashboard release metadata at 0.5.10.
- Increment Android versionCode to 17.

## Important limitations

- Android may restrict access to neighbour/ARP tables, so MAC addresses can be unavailable.
- VLAN boundaries, Wi-Fi client isolation and device firewalls can hide devices from a phone connected to one network segment.
- Port fingerprints are clues, not proof of exact device model or operating system.
- The 50 release-readiness contracts are static guardrails, not a substitute for a successful build and physical-device field testing.
- RouterOS, UniFi and SNMP management integrations remain read-only and require the local Agent on a trusted computer; remote access is not enabled.

## Automated validation

- CI runs the Agent unit/safety tests, dashboard JavaScript checks, release metadata checks, and 50 static release-readiness contracts before packaging.
- A passing CI build does not replace the physical Android field test.

## Field validation

Follow [the Android 0.5.10 field test checklist](ANDROID_FIELD_TEST_0.5.10.md) and compare discovery results with the router/controller inventory before relying on completeness.

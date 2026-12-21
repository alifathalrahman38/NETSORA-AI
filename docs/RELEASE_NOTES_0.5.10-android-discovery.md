# NETSORA AI 0.5.10 — Android discovery hardening

## Android LAN scan
- Reduced the native probe worker pool from 96 to 48 concurrent workers to lower memory, socket, and CPU pressure on mid-range phones.
- Reduced each TCP connect timeout from 180 ms to 120 ms and ICMP reachability timeout from 250 ms to 200 ms to improve scan responsiveness on busy subnets.
- Added a measured `scan_duration_ms` field to the native discovery result for transparent scan diagnostics.
- Preserved the bounded private IPv4 scan range, existing device evidence fields, and the existing in-progress scan guard.

## Safety and accuracy
- Scans remain restricted to private IPv4 ranges and the existing maximum subnet size.
- TCP/ICMP observations remain evidence, not proof of an exact device model.
- MAC visibility continues to depend on Android OS and neighbour-table access.
- No router configuration changes or remote access were introduced.

## Validation status
- Source changes are committed to a review branch.
- Android build and device-level school Wi-Fi validation must pass before these changes are treated as a tested release.

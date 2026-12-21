# NETSORA AI 0.5.10 — Android discovery timeout tuning

## Android LAN scan
- Reduced the ICMP reachability wait from 250 ms to 200 ms per target to reduce time spent waiting on hosts that do not answer reachability probes.
- Preserved the existing 48-worker pool, TCP connect timeout, scan progress reporting, and measured scan-duration reporting already present in the main branch.
- Kept the current private IPv4 subnet validation and in-progress scan guard unchanged.

## Safety and accuracy
- Scans remain restricted to private IPv4 ranges and the existing maximum subnet size.
- TCP/ICMP observations remain evidence, not proof of an exact device model.
- MAC visibility continues to depend on Android OS and neighbour-table access.
- No router configuration changes, credential storage, or remote access were introduced.

## Validation status
- Changes are proposed in a review branch.
- Automated Android build and CI checks must pass before treating this change as a tested release.
- A real Android device and school Wi-Fi field test is still required.

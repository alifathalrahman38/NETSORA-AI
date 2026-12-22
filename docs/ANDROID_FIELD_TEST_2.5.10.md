# NETSORA AI 2.5.10 — Android field validation

This checklist is a **test procedure**, not a claim that the checks have already passed. Run it only on networks you own or are authorized to administer. Android discovery is a local, bounded IPv4 scan; it does not guarantee visibility of every client or exact model identification.

## A. Installation and permissions
1. Download the Android debug artifact from the matching successful GitHub Actions run.
2. Extract the APK from the downloaded ZIP.
3. Confirm the APK package is NETSORA AI before installing.
4. Install on a supported Android device.
5. Launch the app and confirm the dashboard renders without a blank screen.
6. Confirm Arabic RTL layout and navigation remain usable.
7. Confirm the app can return to the dashboard after backgrounding.
8. Confirm relaunch does not lose the saved local inventory unexpectedly.
9. Confirm no location permission prompt is incorrectly presented as mandatory for the native scan.
10. Confirm Wi-Fi is enabled and connected to the authorized test LAN.

## B. Network discovery
11. Open the discovery screen.
12. Confirm the detected CIDR belongs to the currently connected private Wi-Fi network.
13. Compare the displayed subnet with the phone's Wi-Fi details/router DHCP configuration.
14. Confirm a non-private network is rejected.
15. Confirm an unsupported prefix is rejected with a clear Arabic explanation.
16. Confirm the network address, not a host address, is used for the scan.
17. Start one scan and confirm progress is visible.
18. Tap scan again while it is running and confirm a second scan is refused.
19. Confirm the scan does not freeze dashboard navigation.
20. Confirm the scan finishes or reports a partial result instead of claiming full completion after timeout.

## C. Device inventory and evidence
21. Compare discovered IP addresses with the router's active DHCP/ARP/neighbour list.
22. Confirm a reachable phone or laptop is represented when it responds to a probe.
23. Confirm devices that block ICMP may still be discovered through an open TCP service.
24. Confirm ARP-only entries are labelled as ARP observations.
25. Confirm MAC is blank when Android does not expose it; do not infer a MAC.
26. Confirm randomized/private MAC addresses are not assigned a guessed manufacturer.
27. Confirm vendor labels are explicitly treated as OUI hints, not exact model proof.
28. Confirm model remains unknown unless a device interface or supported management protocol supplies it.
29. Confirm OS remains unknown unless supported evidence exists.
30. Confirm open ports and discovery sources are shown as evidence, not certainty.

## D. Network device coverage
31. Test a MikroTik RouterOS 6.49 device in a lab or authorized segment.
32. Test a MikroTik RouterOS 7 device in a lab or authorized segment.
33. Confirm port-based hints do not claim a MikroTik model number.
34. Test one managed Wi-Fi access point and compare its identity with its controller.
35. Test one printer and compare IP/MAC with its admin page.
36. Test one camera/NVR and compare the result with its own admin page.
37. Test one attendance/fingerprint terminal and compare its identity with its admin page.
38. Confirm devices with closed probe ports are not falsely reported as offline.
39. Confirm segmented VLANs are not presented as fully scanned from a phone connected to only one VLAN.
40. Confirm client isolation / guest Wi-Fi limitations are explained when peer devices are hidden.

## E. Reliability and safety
41. Repeat the same scan and check that duplicate rows are not created in saved inventory.
42. Test a small subnet first, then the intended authorized subnet.
43. Confirm the scanner remains bounded to at most 2,046 usable IPv4 hosts.
44. Confirm repeated taps cannot create overlapping scans.
45. Confirm no router configuration is changed during discovery.
46. Confirm no credentials are requested for passive/local discovery.
47. Confirm router/API actions remain read-only unless a separate approved workflow explicitly exists.
48. Save an inventory backup and verify that it can be restored.
49. Record Android model, Android version, Wi-Fi subnet, reported scan duration, scanned/total address counts, found-device count, and any partial-scan warning.
50. Mark the field test complete only after comparing the results with the router/controller inventory and documenting missing devices.

## Release validation status

This checklist is a required field-validation procedure. It has not been marked complete by the build pipeline. A successful CI build does not prove complete device discovery or compatibility with every router, access point, camera/NVR or attendance terminal.

## Known Android limitations

- Android versions and OEM builds may restrict access to neighbour/ARP tables. A missing MAC is therefore an expected limitation, not proof that a device has no MAC.
- A phone connected to one SSID/VLAN cannot reliably enumerate clients isolated by the access point, firewall, or other VLAN boundaries.
- TCP service probes use a 120 ms connection timeout to reduce scan time; slow or congested devices may therefore be missed and should be cross-checked against router/controller tables.
- Port fingerprints can suggest device classes but cannot reliably identify exact vendor/model/firmware.
- For authoritative inventory across VLANs and managed devices, use a read-only router/controller/SNMP integration or an authorized local Agent on a machine with access to those networks.
- Do not expose the local Agent to the public internet. Remote monitoring requires a separately reviewed, authenticated secure design.


## Large-scope Agent discovery (separate from Android-native scan)

- Android-native discovery is bounded to one private IPv4 subnet with at most 2,046 usable hosts.
- The local Python Agent can accept multiple explicitly supplied private IPv4 CIDRs up to a combined maximum of 1,000,000 usable addresses per job. It splits wider ranges into /21 work units and processes them sequentially.
- The Agent job stores at most 50,000 device rows in memory. A result-cap warning means the inventory is incomplete and must be supplemented with router/controller/SNMP data; it is not a complete census.
- Agent discovery is available only on the machine/network where the Agent is running and bound to loopback. This does not create phone-to-PC remote connectivity. A separate authenticated pairing/tunnel is required before a phone can control an Agent on another device.
- The dashboard exposes an Agent-only stop control. Cancellation is cooperative: the current /21 unit may finish before the worker reports the cancelled state.
- Validate progress, cancellation, pagination (offset/limit), storage truncation, worker exceptions, and restart behavior before using large ranges in production.
- Never expose the Agent listener on a LAN/public interface as a shortcut. Do not scan public, loopback, link-local, multicast, reserved, or unowned ranges.

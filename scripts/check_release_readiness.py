#!/usr/bin/env python3
"""Fifty release-readiness contracts for NETSORA AI 2.5.10.

These are static guardrails, not a substitute for physical-device or field testing.
"""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return (ROOT / path).read_text(encoding="utf-8")

agent = read("agent/netsora_agent.py")
registry = read("agent/device_registry.py")
routeros = read("agent/routeros.py")
dashboard = read("index.html")
manifest = json.loads(read("manifest.webmanifest"))
gradle = read("android/app/build.gradle")
android_manifest = read("android/app/src/main/AndroidManifest.xml")
workflow = read(".github/workflows/netsora-builds.yml")
readme = read("README.md")
play = read("docs/GOOGLE_PLAY_RELEASE.md")
notes = read("docs/RELEASE_NOTES_2.5.10.md")

checks = [
    ("01 Agent release version", 'VERSION = "2.5.10"' in agent),
    ("02 Android version name", "versionName '2.5.10'" in gradle),
    ("03 Android version code", "versionCode 2510" in gradle),
    ("04 PWA release version", manifest.get("version") == "2.5.10"),
    ("05 Android application id", "applicationId 'com.netsora.ai'" in gradle),
    ("06 Android minimum API", "minSdk 23" in gradle),
    ("07 Android target API", "targetSdk 36" in gradle),
    ("08 Agent loopback bind", 'ThreadingHTTPServer(("127.0.0.1", 8765)' in agent),
    ("09 Agent host allowlist", "ALLOWED_HOSTS" in agent and "localhost:8765" in agent),
    ("10 Agent origin allowlist", "ALLOWED_ORIGINS" in agent and "validate_agent_origin" in agent),
    ("11 Remote access remains disabled", '"remote_access": {"enabled": False' in agent),
    ("12 Vendor integrations read-only", '"mode": "read_only"' in agent),
    ("13 RouterOS adapter uses API SSL", '"TLS/API-SSL"' in agent),
    ("14 RouterOS command allowlist exists", "READ_ONLY_COMMANDS" in routeros),
    ("15 RouterOS host validation exists", "validate_router_host" in routeros),
    ("16 RouterOS port validation exists", "validate_router_port" in routeros),
    ("17 Discovery IPv4-only guard", "network.version != 4" in agent),
    ("18 Discovery private-network guard", "not network.is_private" in agent),
    ("19 Discovery /21 ceiling", "network.prefixlen < 21" in agent),
    ("20 Monitor request limit", "len(values) > 100" in agent),
    ("21 Monitor private-address validation", "not ip.is_private" in agent),
    ("22 Bounded monitor concurrency", "max_workers=min(20, len(targets))" in agent),
    ("23 Bounded discovery concurrency", "max_workers=min(128, len(hosts))" in agent),
    ("24 Bounded probe concurrency", "max_workers=24" in agent),
    ("25 ARP discovery source", "def arp_table()" in agent),
    ("26 Reverse DNS evidence", "socket.gethostbyaddr(ip)" in agent),
    ("27 TCP fingerprint evidence", "open_ports" in agent and "PORTS = (" in agent),
    ("28 OUI vendor validation", "def vendor_from_mac" in agent),
    ("29 Randomized MAC caution", "MAC خاص/عشوائي" in agent),
    ("30 Attendance classification is cautious", "جهاز حضور/بصمة محتمل" in agent and "يلزم تأكيد" in agent),
    ("31 NVR classification is cautious", "كاميرا IP أو NVR محتمل" in agent),
    ("32 Registry normalizes MAC addresses", "def _mac(value" in registry),
    ("33 Registry validates private IPv4", "def _ip(value" in registry),
    ("34 Registry skips placeholder identities", "def _first_real" in registry),
    ("35 Registry keeps source provenance", '"source_records"' in registry),
    ("36 Registry records identity conflicts", '"conflicts"' in registry),
    ("37 Registry merges by MAC", "by_mac.get(item[\"mac\"])" in registry),
    ("38 Registry merges by private IP", "by_ip.get(item[\"ip\"])" in registry),
    ("39 Dashboard exposes asset search", 'id="assetSearch"' in dashboard),
    ("40 Dashboard supports JSON backup", 'id="exportBtn"' in dashboard),
    ("41 Dashboard supports CSV export", 'id="exportCsvBtn"' in dashboard),
    ("42 Dashboard bounds imported JSON size", "file.size>10*1024*1024" in dashboard),
    ("43 Dashboard neutralizes CSV formulas", "if(/^[=+@-]/.test(value.trimStart()))" in dashboard),
    ("44 Dashboard paginates inventory", "INVENTORY_PAGE_SIZE=50" in dashboard),
    ("45 Dashboard progressively renders topology", "MAP_GROUP_PAGE_SIZE=12" in dashboard),
    ("46 Dashboard batches monitoring", "const batchSize=100" in dashboard),
    ("47 Dashboard retains state-transition history", "عاد الجهاز للاستجابة" in dashboard),
    ("48 Android blocks cleartext traffic", 'android:usesCleartextTraffic="false"' in android_manifest),
    ("49 CI runs Agent and dashboard gates", "agent-tests:" in workflow and "dashboard-check:" in workflow),
    ("50 Google Play checklist matches 2.5.10", "2.5.10" in play and "versionCode 2510" in play),
]

failed = [name for name, passed in checks if not passed]
if failed:
    raise SystemExit("NETSORA release-readiness failed:\n- " + "\n- ".join(failed))
print(f"NETSORA release-readiness passed: {len(checks)}/50 contracts.")

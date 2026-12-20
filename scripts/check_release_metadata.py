#!/usr/bin/env python3
"""Fail CI when NETSORA release identifiers drift between app components."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")

agent = read("agent/netsora_agent.py")
tests = read("agent/test_netsora_agent.py")
gradle = read("android/app/build.gradle")
native = read("android/app/src/main/java/com/netsora/ai/MainActivity.java")
dashboard = read("index.html")
manifest = read("manifest.webmanifest")

def one(pattern: str, content: str, label: str) -> str:
    match = re.search(pattern, content, re.MULTILINE)
    if not match:
        raise SystemExit(f"Missing release metadata: {label}")
    return match.group(1)

version = one(r'^VERSION = "([0-9]+[.][0-9]+[.][0-9]+)"', agent, "Agent VERSION")
android_version = one(r"versionName ['\"]([^'\"]+)['\"]", gradle, "Android versionName")
version_code = int(one(r"versionCode ([0-9]+)", gradle, "Android versionCode"))
native_version = one(r'return "([0-9]+[.][0-9]+[.][0-9]+)-android-native";', native, "Android native bridge")
test_version = one(r'self[.]assertEqual[(]VERSION, "([^"]+)"[)]', tests, "Agent test version")
manifest_version = one(r'"version": "([^"]+)"', manifest, "PWA manifest version")

checks = {
    "Agent": version,
    "Android Gradle": android_version,
    "Android native bridge": native_version,
    "Agent tests": test_version,
    "PWA manifest": manifest_version,
}
for component, found in checks.items():
    if found != version:
        raise SystemExit(f"Version mismatch: {component}={found}, Agent={version}")
if version_code < 1:
    raise SystemExit("Android versionCode must be a positive integer.")
if "0.5.3" in dashboard:
    raise SystemExit("Dashboard contains a stale 0.5.3 label.")
if f"v{version}" not in dashboard:
    raise SystemExit(f"Dashboard does not advertise v{version}.")
print(f"NETSORA release metadata consistent: {version} (Android versionCode {version_code})")

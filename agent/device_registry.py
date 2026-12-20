"""Canonical, source-aware device registry for NETSORA AI.

The registry merges observations by MAC first, then private IPv4 address.
It preserves source provenance and conflicting values instead of silently
overwriting evidence. It performs no network operations.
"""
from __future__ import annotations

import ipaddress
import re
from typing import Any

# IPv4 ranges reserved for documentation, benchmarking, and shared CGNAT.
# They must never be treated as live LAN device identities.
NON_DEVICE_IPV4_RANGES = tuple(ipaddress.ip_network(value) for value in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24",
    "100.64.0.0/10", "198.18.0.0/15",
))

def _clean(value: Any) -> str:
    return str(value).strip() if value is not None else ""

def _mac(value: Any) -> str:
    """Normalize an individual unicast MAC; reject group and placeholder IDs."""
    raw = _clean(value).replace("-", ":").lower()
    if not re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", raw):
        return ""
    octets = bytes(int(part, 16) for part in raw.split(":"))
    # The I/G bit marks multicast/group addresses, not a device interface.
    # All-zero and broadcast addresses are also unusable as device identities.
    if octets == b"\x00" * 6 or octets == b"\xff" * 6 or octets[0] & 0x01:
        return ""
    return raw


def _first_mac(row: dict, *keys: str) -> str:
    """Skip empty/invalid aliases so a later valid adapter field is retained."""
    for key in keys:
        value = _mac(row.get(key))
        if value:
            return value
    return ""

def _ip(value: Any) -> str:
    raw = _clean(value)
    try:
        parsed = ipaddress.ip_address(raw)
        if (parsed.version == 4 and parsed.is_private and not parsed.is_global
                and not parsed.is_loopback and not parsed.is_link_local
                and not parsed.is_multicast and not parsed.is_unspecified
                and not parsed.is_reserved
                and not any(parsed in network for network in NON_DEVICE_IPV4_RANGES)):
            return str(parsed)
    except ValueError:
        pass
    return ""

def _first(row: dict, *keys: str) -> str:
    for key in keys:
        value = _clean(row.get(key))
        if value:
            return value
    return ""

def _first_real(row: dict, *keys: str) -> str:
    """Return the first useful value, skipping placeholders in every alias.

    Adapters often provide a placeholder in one field and a real value in a
    later alias (for example hostname="unknown", identity="SW-CORE").
    Checking only the first populated alias silently discarded that evidence.
    """
    placeholders = {
        "unknown", "unknown device", "غير معروف", "اسم غير معروف",
        "الشركة غير معروفة", "غير معروف من mac", "mac غير متاح",
        "غير محدد", "نوع غير محدد", "جهاز غير محدد",
        "جهاز شبكة عبر snmp", "unifi network device", "network device",
        "generic device", "n/a", "none",
    }
    for key in keys:
        value = _clean(row.get(key))
        if value and value.strip().lower() not in placeholders:
            return value
    return ""

def normalize_observation(row: dict, source: str) -> dict:
    """Convert one adapter row into the common inventory contract."""
    ip = _ip(_first(row, "ip", "host", "address", "ip_address", "management_ip"))
    mac = _first_mac(row, "mac", "mac-address", "mac_address", "macAddress", "macaddr", "hwaddr", "hardware_address")
    vendor = _first_real(row, "vendor", "manufacturer")
    model = _first_real(row, "model", "board", "neighbor_board", "product")
    hostname = _first_real(row, "hostname", "host-name", "host_name", "identity",
                      "neighbor_identity", "name", "device_name")
    serial = _first_real(row, "serial", "serial_number", "serial-number", "sn")
    role = _first_real(row, "device_type", "type", "role", "category")
    # Generic adapter labels must not mask a more specific classification
    # learned from another source (e.g. SNMP identity after a UniFi client row).
    if role.strip().lower() in {"جهاز شبكة عبر snmp", "unifi network device",
                                "network device", "generic device"}:
        role = ""
    if not role:
        role = "جهاز غير محدد"
    return {
        "ip": ip, "mac": mac, "hostname": hostname, "vendor": vendor,
        "model": model, "serial": serial, "role": role,
        "platform": _first(row, "platform", "neighbor_platform", "os"),
        "version": _first(row, "version", "neighbor_version", "os_version"),
        "interface": _first(row, "interface", "port", "if_name"),
        "bridge": _first(row, "bridge", "bridge_port_bridge"),
        "bridge_port": _first(row, "bridge_port", "on-interface"),
        "vlan_id": _first(row, "vlan_id", "vid", "pvid", "bridge_port_pvid"),
        "status": _first(row, "status", "state", "lease_status"),
        "confidence": row.get("confidence", row.get("classification_confidence", 0.0)),
        "evidence": list(row.get("evidence", row.get("classification_evidence", [])))
                    if isinstance(row.get("evidence", row.get("classification_evidence", [])), list)
                    else [],
        "sources": [source],
        "source_records": [{"source": source, "raw": row}],
    }

def merge_observations(source_rows: dict[str, list[dict]]) -> list[dict]:
    """Merge rows from local discovery, RouterOS, UniFi and SNMPv3."""
    devices: list[dict] = []
    by_mac: dict[str, dict] = {}
    by_ip: dict[str, dict] = {}

    for source, rows in source_rows.items():
        if not isinstance(rows, list):
            continue
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            item = normalize_observation(raw, str(source))
            if not item["ip"] and not item["mac"] and not item["hostname"]:
                continue
            existing = by_mac.get(item["mac"]) if item["mac"] else None
            identity_conflict = None
            if existing is None and item["ip"]:
                candidate = by_ip.get(item["ip"])
                # A reused DHCP address with two different valid MACs is a
                # different device identity. Preserve the collision as evidence.
                if candidate is not None and candidate.get("mac") and item["mac"] and candidate["mac"] != item["mac"]:
                    identity_conflict = {"field": "mac",
                                         "values": [candidate["mac"], item["mac"]],
                                         "reason": "same private IPv4 observed with different MAC identities"}
                    if identity_conflict not in candidate["conflicts"]:
                        candidate["conflicts"].append(identity_conflict)
                elif candidate is not None:
                    existing = candidate
            if existing is None:
                existing = {
                    "id": "device-" + str(len(devices) + 1).zfill(4),
                    "ip": "", "mac": "", "hostname": "", "vendor": "",
                    "model": "", "serial": "", "role": "جهاز غير محدد", "platform": "",
                    "version": "", "interface": "", "bridge": "",
                    "bridge_port": "", "vlan_id": "", "status": "",
                    "confidence": 0.0, "evidence": [], "sources": [],
                    "source_records": [], "conflicts": [],
                }
                devices.append(existing)
                if identity_conflict:
                    existing["conflicts"].append(identity_conflict)
            # Prefer populated values; record disagreements for operator review.
            for field in ("ip", "mac", "hostname", "vendor", "model", "serial", "role",
                          "platform", "version", "interface", "bridge",
                          "bridge_port", "vlan_id", "status"):
                incoming = item[field]
                current = existing[field]
                if not incoming:
                    continue
                if not current or (field == "role" and current == "جهاز غير محدد"):
                    existing[field] = incoming
                elif current != incoming and field in ("ip", "mac", "hostname", "vendor", "model", "serial"):
                    conflict = {"field": field, "values": [current, incoming]}
                    if conflict not in existing["conflicts"]:
                        existing["conflicts"].append(conflict)
            try:
                existing["confidence"] = max(float(existing["confidence"] or 0),
                                             float(item["confidence"] or 0))
            except (TypeError, ValueError):
                pass
            for evidence in item["evidence"]:
                if evidence not in existing["evidence"]:
                    existing["evidence"].append(evidence)
            if source not in existing["sources"]:
                existing["sources"].append(source)
            existing["source_records"].extend(item["source_records"])
            if existing["mac"]:
                by_mac[existing["mac"]] = existing
            if existing["ip"]:
                by_ip[existing["ip"]] = existing

    return devices

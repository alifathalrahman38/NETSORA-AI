"""Deployment profiles let each school/company select its own device mix.

Profiles contain inventory scope and adapter IDs only. Credentials are deliberately
excluded and must be supplied at connection time through a secure local UI.
"""
from __future__ import annotations

import ipaddress
import re
from adapter_framework import DEFAULT_REGISTRY


def validate_profile(profile: dict) -> dict:
    if not isinstance(profile, dict):
        raise ValueError("Deployment profile must be an object.")
    name = str(profile.get("name", "")).strip()
    if not name or len(name) > 100:
        raise ValueError("Profile name is required and must be at most 100 characters.")
    profile_id = str(profile.get("id", "")).strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,47}", profile_id):
        raise ValueError("Profile id must be 2–48 lowercase letters, digits, '_' or '-'.")
    networks = profile.get("networks", [])
    if not isinstance(networks, list) or len(networks) > 32:
        raise ValueError("A profile may contain at most 32 private IPv4 networks.")
    normalized_networks = []
    for value in networks:
        try:
            network = ipaddress.ip_network(str(value), strict=False)
        except ValueError as exc:
            raise ValueError("Invalid network CIDR in deployment profile.") from exc
        if network.version != 4 or not network.is_private or network.prefixlen < 21:
            raise ValueError("Only private IPv4 networks /21 or smaller are allowed.")
        normalized_networks.append(str(network))
    adapter_ids = profile.get("adapters", [])
    if not isinstance(adapter_ids, list) or len(adapter_ids) > 64:
        raise ValueError("A profile may select at most 64 adapters.")
    if len(set(adapter_ids)) != len(adapter_ids):
        raise ValueError("Duplicate adapter IDs are not allowed.")
    unknown = [value for value in adapter_ids
               if not isinstance(value, str) or DEFAULT_REGISTRY.get(value) is None]
    if unknown:
        raise ValueError("Unknown adapter IDs: " + ", ".join(map(str, unknown)))
    departments = profile.get("departments", [])
    if not isinstance(departments, list) or len(departments) > 32:
        raise ValueError("A profile may contain at most 32 departments.")
    clean_departments = []
    for item in departments:
        if not isinstance(item, dict):
            raise ValueError("Each department must be an object.")
        dep_id = str(item.get("id", "")).strip().lower()
        dep_name = str(item.get("name", "")).strip()
        vlan = item.get("vlan")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", dep_id) or not dep_name or len(dep_name) > 80:
            raise ValueError("Department requires a valid id and name.")
        if vlan is not None and (not isinstance(vlan, int) or isinstance(vlan, bool) or not 1 <= vlan <= 4094):
            raise ValueError("VLAN must be an integer from 1 to 4094.")
        clean_departments.append({"id": dep_id, "name": dep_name, "vlan": vlan})
    return {
        "id": profile_id, "name": name,
        "networks": list(dict.fromkeys(normalized_networks)),
        "adapters": list(adapter_ids), "departments": clean_departments,
        "credentials_stored": False,
    }

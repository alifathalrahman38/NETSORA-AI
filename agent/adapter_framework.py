"""Pluggable, vendor-neutral adapter contracts for NETSORA AI.

Adapters are registered explicitly by trusted application code. This module never
imports modules named by a network response and never persists credentials.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class AdapterSpec:
    adapter_id: str
    display_name: str
    vendors: tuple[str, ...]
    categories: tuple[str, ...]
    transports: tuple[str, ...]
    capabilities: tuple[str, ...]
    mode: str = "read_only"
    implemented: bool = False
    credential_fields: tuple[str, ...] = ()
    notes: str = ""


@dataclass
class AdapterContext:
    """Per-request context. Secrets must not be logged or stored."""
    target: str
    credentials: dict[str, str] = field(default_factory=dict)
    options: dict[str, Any] = field(default_factory=dict)


class AdapterRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, AdapterSpec] = {}
        self._executors: dict[str, Callable[[AdapterContext], dict]] = {}

    def register(self, spec: AdapterSpec,
                 executor: Callable[[AdapterContext], dict] | None = None) -> None:
        if not spec.adapter_id or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in spec.adapter_id):
            raise ValueError("Invalid adapter id.")
        if spec.adapter_id in self._specs:
            raise ValueError(f"Adapter already registered: {spec.adapter_id}")
        if spec.mode != "read_only":
            raise ValueError("Only read-only adapters may be registered in this release.")
        self._specs[spec.adapter_id] = spec
        if executor is not None:
            self._executors[spec.adapter_id] = executor

    def get(self, adapter_id: str) -> AdapterSpec | None:
        return self._specs.get(adapter_id)

    def list(self, *, category: str | None = None,
             implemented_only: bool = False) -> list[dict]:
        rows = []
        for spec in self._specs.values():
            if category and category not in spec.categories:
                continue
            if implemented_only and not spec.implemented:
                continue
            rows.append(spec_payload(spec, callable=spec.adapter_id in self._executors))
        return rows

    def execute(self, adapter_id: str, context: AdapterContext) -> dict:
        spec = self._specs.get(adapter_id)
        executor = self._executors.get(adapter_id)
        if spec is None:
            raise ValueError("Unknown adapter.")
        if executor is None or not spec.implemented:
            raise RuntimeError("This adapter is a capability profile only; its vendor API connector is not implemented.")
        if not isinstance(context, AdapterContext):
            raise ValueError("Invalid adapter context.")
        missing = [key for key in spec.credential_fields if not context.credentials.get(key)]
        if missing:
            raise ValueError("Missing required credentials: " + ", ".join(missing))
        result = executor(context)
        if not isinstance(result, dict):
            raise RuntimeError("Adapter returned an invalid inventory payload.")
        return result


def spec_payload(spec: AdapterSpec, *, callable: bool = False) -> dict:
    return {
        "id": spec.adapter_id, "name": spec.display_name,
        "vendors": list(spec.vendors), "categories": list(spec.categories),
        "transports": list(spec.transports), "capabilities": list(spec.capabilities),
        "mode": spec.mode, "implemented": spec.implemented,
        "callable": bool(callable), "credential_fields": list(spec.credential_fields),
        "notes": spec.notes,
    }


def build_default_registry() -> AdapterRegistry:
    registry = AdapterRegistry()
    profiles = [
        AdapterSpec("routeros", "MikroTik RouterOS", ("MikroTik",),
            ("router", "switch", "firewall"), ("api-ssl",),
            ("identity", "interfaces", "bridge", "neighbors", "traffic-counters"),
            implemented=True, credential_fields=("username", "password"),
            notes="Read-only RouterOS API-SSL adapter; RouterOS 6.49 and 7."),
        AdapterSpec("unifi", "Ubiquiti UniFi Network", ("Ubiquiti",),
            ("wifi-controller", "switch", "access-point"), ("https-api",),
            ("devices", "clients", "health"), implemented=True,
            credential_fields=("username", "password"),
            notes="Read-only UniFi OS/Network API adapter."),
        AdapterSpec("snmpv3", "Generic SNMPv3", (),
            ("router", "switch", "access-point", "camera", "server", "ups", "printer"),
            ("snmpv3-authpriv",), ("identity", "interfaces", "if-counters"),
            implemented=True, credential_fields=("username", "auth_key", "priv_key"),
            notes="Generic read-only standard MIB inventory; vendor-specific MIBs are not implied."),
        AdapterSpec("onvif-discovery", "ONVIF WS-Discovery", (),
            ("camera", "nvr"), ("soap-udp-multicast",),
            ("discovery", "announced-model-hints"), implemented=True,
            notes="Discovery only; not authenticated channel administration."),
        AdapterSpec("ssdp-discovery", "SSDP Discovery", (),
            ("camera", "nvr", "server", "network-device"), ("ssdp-udp-multicast",),
            ("discovery", "service-hints"), implemented=True,
            notes="Discovery hints only; returned locations are not fetched automatically."),
    ]
    for spec in profiles:
        registry.register(spec)
    # Vendor profiles are deliberately separate from API connectors.
    vendors = {
        "cisco": ("Cisco", "router", "switch", "wifi-controller"),
        "meraki": ("Cisco Meraki", "wifi-controller", "switch"),
        "huawei": ("Huawei", "router", "switch", "wifi-controller", "server"),
        "h3c": ("H3C", "switch", "wifi-controller"),
        "aruba": ("Aruba", "wifi-controller", "switch"),
        "ruckus": ("Ruckus", "wifi-controller", "access-point"),
        "omada": ("TP-Link", "wifi-controller", "access-point", "switch"),
        "ruijie": ("Ruijie", "wifi-controller", "switch", "access-point"),
        "fortinet": ("Fortinet", "firewall", "router"),
        "palo-alto": ("Palo Alto Networks", "firewall"),
        "hikvision": ("Hikvision", "nvr", "camera"),
        "dahua": ("Dahua", "nvr", "camera"),
        "axis": ("Axis", "camera", "nvr"),
        "hanwha": ("Hanwha Vision", "camera", "nvr"),
        "uniview": ("Uniview", "camera", "nvr"),
        "dell-server": ("Dell", "server", "storage"),
        "hpe-server": ("HPE", "server", "storage"),
        "vmware": ("VMware", "virtualization", "server"),
        "proxmox": ("Proxmox", "virtualization", "server"),
        "synology": ("Synology", "nas", "storage"),
        "qnap": ("QNAP", "nas", "storage"),
        "zkteco": ("ZKTeco", "attendance"),
        "apc": ("APC", "ups"),
    }
    for adapter_id, (vendor, *categories) in vendors.items():
        registry.register(AdapterSpec(
            adapter_id, vendor + " capability profile", (vendor,), tuple(categories),
            ("snmpv3", "vendor-api-when-implemented"), ("identity-hints",),
            implemented=False,
            notes="Fingerprint profile only. A proprietary authenticated API connector is not included yet."
        ))
    return registry


DEFAULT_REGISTRY = build_default_registry()


def normalize_observation(row: dict, *, source: str) -> dict:
    """Return a small canonical, source-tagged record without guessing missing fields."""
    if not isinstance(row, dict) or not source:
        raise ValueError("An observation object and source are required.")
    allowed = ("ip", "mac", "hostname", "vendor", "model", "device_type",
               "platform", "version", "serial", "confidence", "evidence",
               "status", "interfaces", "clients", "channels")
    result = {key: row[key] for key in allowed if key in row}
    result["source"] = source
    result["identity_confidence"] = result.pop("confidence", None)
    result["observed"] = True
    return result

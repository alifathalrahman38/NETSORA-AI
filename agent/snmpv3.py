"""Optional SNMPv3 read-only inventory adapter.

Requires the optional dependency: pysnmp>=7,<8.
SNMPv3 authPriv is required; credentials are never persisted. The adapter
performs GET/WALK operations only and never sends SET requests.
"""
from __future__ import annotations

import ipaddress
import asyncio


def validate_snmp_target(host: str, port: int = 161) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("SNMP target must be a private IPv4 address.") from exc
    if (address.version != 4 or not address.is_private or address.is_global or
            address.is_loopback or address.is_link_local or address.is_multicast or
            address.is_unspecified or address.is_reserved):
        raise ValueError("SNMP target must be a private LAN IPv4 address.")
    if int(port) != 161:
        raise ValueError("Only the standard SNMP UDP port 161 is permitted.")
    return str(address)


class SNMPv3Error(Exception):
    """SNMPv3 transport, authentication, or protocol error."""



def classify_snmp_identity(identity: dict) -> dict:
    """Infer vendor and broad role only from explicit SNMP identity strings."""
    description = str(identity.get("sysDescr", "") or "").strip()
    object_id = str(identity.get("sysObjectID", "") or "").strip()
    name = str(identity.get("sysName", "") or "").strip()
    evidence_text = " ".join((description, object_id, name)).lower()
    vendors = (
        ("MikroTik", ("mikrotik", "routeros")),
        ("Ubiquiti", ("ubiquiti", "unifi")),
        ("Cisco", ("cisco",)),
        ("Huawei", ("huawei",)),
        ("Hikvision", ("hikvision",)),
        ("Dahua", ("dahua",)),
        ("Aruba", ("aruba", "hewlett packard enterprise")),
        ("TP-Link", ("tp-link", "tplink")),
        ("ZKTeco", ("zkteco",)),
        ("Axis", ("axis communications", "axis network camera")),
        ("Uniview", ("uniview", "unv")),
        ("Hanwha Vision", ("hanwha", "wisenet")),
        ("Bosch", ("bosch security",)),
        ("Vivotek", ("vivotek",)),
        ("Reolink", ("reolink",)),
        ("Ruckus", ("ruckus",)),
        ("Ruijie", ("ruijie", "rey ee")),
        ("Cambium", ("cambium",)),
        ("Grandstream", ("grandstream",)),
        ("Fortinet", ("fortinet", "fortigate")),
        ("Juniper", ("juniper",)),
        ("Netgear", ("netgear",)),
        ("Zyxel", ("zyxel",)),
        ("D-Link", ("d-link", "dlink")),
    )
    vendor = next((label for label, terms in vendors
                   if any(term in evidence_text for term in terms)), "")
    role = "جهاز شبكة عبر SNMP"
    if any(term in evidence_text for term in (
            "hikvision", "dahua", "axis", "uniview", "hanwha", "wisenet",
            "bosch security", "vivotek", "reolink", "network video recorder")):
        role = "كاميرا أو NVR محتمل"
    elif "zkteco" in evidence_text:
        role = "جهاز حضور/بصمة محتمل"
    elif any(term in evidence_text for term in (
            "wireless access point", "wlan", "wifi", "wi-fi", "access point")):
        role = "نقطة وصول Wi-Fi محتملة"
    elif vendor in ("MikroTik", "Ubiquiti", "Cisco", "Huawei", "Aruba", "TP-Link",
                    "Ruckus", "Ruijie", "Cambium", "Fortinet", "Juniper", "Netgear",
                    "Zyxel", "D-Link"):
        role = "راوتر أو سويتش أو نقطة وصول"
    model = description[:160] if description else ""
    confidence = 0.85 if vendor else 0.55
    evidence = [value for value in (description, object_id) if value]
    return {"vendor": vendor, "model": model, "device_type": role,
            "confidence": confidence, "evidence": evidence}

def parse_interface_varbinds(varbinds) -> list[dict]:
    """Group standard IF-MIB ifTable columns into readable interface records."""
    root = "1.3.6.1.2.1.2.2.1."
    columns = {
        "1": "index", "2": "name", "3": "type", "4": "mtu",
        "5": "speed", "6": "mac", "7": "admin_status",
        "8": "oper_status", "9": "last_change", "10": "in_octets",
        "16": "out_octets",
    }
    rows = {}
    for oid, value in varbinds:
        text_oid = str(oid)
        if not text_oid.startswith(root):
            continue
        suffix = text_oid[len(root):].split(".")
        if len(suffix) != 2 or suffix[0] not in columns or not suffix[1].isdigit():
            continue
        field, index = columns[suffix[0]], int(suffix[1])
        row = rows.setdefault(index, {"index": index})
        rendered = value.prettyPrint() if hasattr(value, "prettyPrint") else str(value)
        row[field] = str(rendered)
    result = []
    for index in sorted(rows):
        row = rows[index]
        if row.get("index") is not None:
            row["status"] = row.get("oper_status", "")
            result.append(row)
    return result


class SNMPv3Client:
    """Read-only SNMPv3 authPriv inventory using PySNMP 7."""

    def __init__(self, host: str, username: str, auth_key: str, priv_key: str,
                 *, auth_protocol: str = "SHA", priv_protocol: str = "AES",
                 port: int = 161, timeout: float = 2.0, retries: int = 1):
        self.host = validate_snmp_target(host, port)
        if not username or not auth_key or not priv_key:
            raise ValueError("SNMPv3 username, authentication key and privacy key are required.")
        if auth_protocol not in ("SHA", "SHA256", "MD5") or priv_protocol not in ("AES", "DES"):
            raise ValueError("Unsupported SNMPv3 security protocol.")
        self.username, self.auth_key, self.priv_key = username, auth_key, priv_key
        self.auth_protocol, self.priv_protocol = auth_protocol, priv_protocol
        self.timeout, self.retries = timeout, retries

    def inventory(self) -> dict:
        try:
            from pysnmp.hlapi.v3arch.asyncio import (
                SnmpEngine, UsmUserData, UdpTransportTarget, ContextData,
                ObjectType, ObjectIdentity, get_cmd, walk_cmd,
                USM_AUTH_HMAC96_SHA, USM_AUTH_HMAC96_MD5,
                USM_AUTH_HMAC192_SHA256, USM_PRIV_CFB128_AES, USM_PRIV_CBC56_DES,
            )
        except ImportError as exc:
            raise SNMPv3Error("Install optional dependency pysnmp>=7,<8 to enable SNMPv3.") from exc

        auth = {"SHA": USM_AUTH_HMAC96_SHA, "SHA256": USM_AUTH_HMAC192_SHA256,
                "MD5": USM_AUTH_HMAC96_MD5}[self.auth_protocol]
        privacy = {"AES": USM_PRIV_CFB128_AES, "DES": USM_PRIV_CBC56_DES}[self.priv_protocol]

        async def collect():
            engine = SnmpEngine()
            user = UsmUserData(self.username, self.auth_key, self.priv_key,
                               authProtocol=auth, privProtocol=privacy)
            target = await UdpTransportTarget.create((self.host, 161),
                                                      timeout=self.timeout, retries=self.retries)
            context = ContextData()
            oids = {
                "sysDescr": "1.3.6.1.2.1.1.1.0",
                "sysObjectID": "1.3.6.1.2.1.1.2.0",
                "sysUpTime": "1.3.6.1.2.1.1.3.0",
                "sysName": "1.3.6.1.2.1.1.5.0",
            }
            identity = {}
            for key, oid in oids.items():
                error, status, index, varbinds = await get_cmd(
                    engine, user, target, context, ObjectType(ObjectIdentity(oid)))
                if error or status:
                    raise SNMPv3Error("SNMPv3 GET failed; verify credentials and device access.")
                identity[key] = str(varbinds[0][1]) if varbinds else ""
            interface_values = []
            async for error, status, index, varbinds in walk_cmd(
                    engine, user, target, context,
                    ObjectType(ObjectIdentity("1.3.6.1.2.1.2.2.1")),
                    lexicographicMode=False):
                if error or status:
                    raise SNMPv3Error("SNMPv3 interface walk failed.")
                interface_values.extend(varbinds)
                # Bound the walk to 16 columns x 1000 interfaces.
                if len(interface_values) >= 16000:
                    break
            interfaces = parse_interface_varbinds(interface_values)
            engine.close_dispatcher()
            return identity, interfaces

        try:
            identity, interfaces = asyncio.run(collect())
        except SNMPv3Error:
            raise
        except Exception as exc:
            raise SNMPv3Error("SNMPv3 query failed; check PySNMP version, reachability and security settings.") from exc
        # Expose evidence-based classification alongside raw identity so
        # inventory consumers can show vendor, probable role and sysDescr model.
        # Unknown identities intentionally keep an empty vendor.
        classification = classify_snmp_identity(identity)
        return {"host": self.host, "version": "SNMPv3", "security_level": "authPriv",
                "identity": identity, "classification": classification,
                "interfaces": interfaces, "read_only": True,
                "credential_storage": "none"}

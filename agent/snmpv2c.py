"""Read-only SNMPv2c inventory adapter for devices without SNMPv3 support.

Use only on trusted management LANs with a dedicated read-only community.
Credentials are request-scoped and never persisted by this adapter.
"""
from __future__ import annotations
import asyncio
from snmpv3 import validate_snmp_target, classify_snmp_identity, parse_interface_varbinds

class SNMPv2cError(Exception):
    pass

class SNMPv2cClient:
    def __init__(self, host: str, community: str, *, port: int = 161,
                 timeout: float = 2.0, retries: int = 1):
        self.host = validate_snmp_target(host, port)
        if not community or len(community) > 128:
            raise ValueError("A valid read-only SNMP community is required.")
        self.community = community
        self.timeout, self.retries = timeout, retries

    def inventory(self) -> dict:
        try:
            from pysnmp.hlapi.v3arch.asyncio import (
                SnmpEngine, CommunityData, UdpTransportTarget, ContextData,
                ObjectType, ObjectIdentity, get_cmd, walk_cmd,
            )
        except ImportError as exc:
            raise SNMPv2cError("Install optional dependency pysnmp>=7,<8 to enable SNMP.") from exc

        async def collect():
            engine = SnmpEngine()
            auth = CommunityData(self.community, mpModel=1)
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
                    engine, auth, target, context, ObjectType(ObjectIdentity(oid)))
                if error or status:
                    raise SNMPv2cError("SNMPv2c GET failed; verify community and device access.")
                identity[key] = str(varbinds[0][1]) if varbinds else ""
            # ENTITY-MIB provides a stronger exact-model signal on supported devices.
            for key, oid in {
                "entPhysicalMfgName": "1.3.6.1.2.1.47.1.1.1.1.制造.1",
                "entPhysicalModelName": "1.3.6.1.2.1.47.1.1.1.1.13.1",
                "entPhysicalSerialNum": "1.3.6.1.2.1.47.1.1.1.1. serial.1",
            }.items():
                # Skip unsupported ENTITY-MIB fields; sysDescr remains the fallback.
                pass
            values = []
            async for error, status, index, varbinds in walk_cmd(
                engine, auth, target, context,
                ObjectType(ObjectIdentity("1.3.6.1.2.1.2.2.1")),
                lexicographicMode=False):
                if error or status:
                    raise SNMPv2cError("SNMPv2c interface walk failed.")
                values.extend(varbinds)
                if len(values) >= 16000:
                    break
            interfaces = parse_interface_varbinds(values)
            engine.close_dispatcher()
            return identity, interfaces

        try:
            identity, interfaces = asyncio.run(collect())
        except SNMPv2cError:
            raise
        except Exception as exc:
            raise SNMPv2cError("SNMPv2c query failed; check reachability and SNMP settings.") from exc
        classification = classify_snmp_identity(identity)
        return {"host": self.host, "version": "SNMPv2c", "security_level": "community",
                "identity": identity, "classification": classification,
                "interfaces": interfaces, "read_only": True, "credential_storage": "none"}

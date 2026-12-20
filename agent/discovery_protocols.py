"""Vendor-neutral multicast discovery helpers for ONVIF and SSDP.

These probes are passive/read-only discovery hints. They do not authenticate to
vendor management APIs or claim that every model exposes these protocols.
"""
from __future__ import annotations
import ipaddress
import re
import socket
import time
import xml.etree.ElementTree as ET

ONVIF_PROBE = b'''<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
 xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
 xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
 xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
 <e:Header><w:MessageID>uuid:netsora-discovery</w:MessageID>
 <w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
 <w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action></e:Header>
 <e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body>
</e:Envelope>'''

SSDP_PROBE = (
    "M-SEARCH * HTTP/1.1\r\n"
    "HOST: 239.255.255.250:1900\r\n"
    'MAN: "ssdp:discover"\r\n'
    "MX: 2\r\n"
    "ST: ssdp:all\r\n\r\n"
).encode("ascii")

def _private_ip(value: str) -> str:
    try:
        ip = ipaddress.ip_address(value)
        if ip.version == 4 and ip.is_private and not ip.is_loopback and not ip.is_link_local:
            return str(ip)
    except ValueError:
        pass
    return ""

def _extract_xml_identity(payload: bytes) -> dict:
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return {}
    values = {}
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1].lower()
        value = (node.text or "").strip()
        if tag in {"xaddrs", "scopes", "endpointreference", "address"} and value:
            values[tag] = value
    return values

def _ip_from_xaddrs(value: str) -> str:
    for url in re.findall(r"https?://([^/\s:]+)(?::\d+)?", value or "", re.I):
        found = _private_ip(url)
        if found:
            return found
    return ""

def discover_multicast(timeout: float = 1.4) -> dict[str, list[dict]]:
    """Collect ONVIF/SSDP announcements on the current LAN, bounded by timeout."""
    found: dict[str, list[dict]] = {}
    probes = (
        (("239.255.255.250", 3702), ONVIF_PROBE, "ONVIF WS-Discovery"),
        (("239.255.255.250", 1900), SSDP_PROBE, "SSDP"),
    )
    for target, payload, protocol in probes:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        try:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            sock.settimeout(0.18)
            sock.sendto(payload, target)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                try:
                    packet, address = sock.recvfrom(65535)
                except socket.timeout:
                    continue
                ip = _private_ip(address[0])
                if not ip:
                    continue
                raw = packet.decode("utf-8", "ignore")
                row = {"ip": ip, "hostname": "", "vendor": "", "model": "",
                       "device_type": "جهاز وسائط/شبكة محتمل",
                       "confidence": 0.62, "evidence": [protocol]}
                if protocol.startswith("ONVIF"):
                    identity = _extract_xml_identity(packet)
                    scopes = identity.get("scopes", "")
                    xaddrs = identity.get("xaddrs", "")
                    row["model"] = scopes[:240]
                    row["management_url"] = xaddrs[:500]
                    row["device_type"] = "كاميرا أو NVR متوافق مع ONVIF"
                    row["confidence"] = 0.88
                    row["evidence"].append("ONVIF ProbeMatch")
                else:
                    headers = {}
                    for line in raw.splitlines()[1:]:
                        if ":" in line:
                            k, v = line.split(":", 1)
                            headers[k.strip().lower()] = v.strip()
                    server = headers.get("server", "")
                    usn = headers.get("usn", "")
                    location = headers.get("location", "")
                    row["model"] = server[:160]
                    row["hostname"] = usn[:160]
                    row["management_url"] = location[:500]
                    row["evidence"].append("SSDP response headers")
                    text = (server + " " + usn + " " + location).lower()
                    if any(x in text for x in ("camera", "onvif", "hikvision", "dahua")):
                        row["device_type"] = "كاميرا أو NVR محتمل"
                        row["confidence"] = 0.78
                found.setdefault(ip, []).append(row)
        except OSError:
            # Multicast may be disabled by the OS, VLAN, AP isolation or firewall.
            continue
        finally:
            sock.close()
    return found

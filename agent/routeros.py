"""Read-only RouterOS API client for RouterOS 6.49 and 7.

Uses the native RouterOS API sentence protocol over API-SSL (TCP/8729).
TLS certificate and hostname verification are enabled by default. No write
commands are exposed by this module.
"""
from __future__ import annotations

import ipaddress
import re
import socket
import ssl
from typing import Iterable

DEFAULT_PORT = 8729
READ_ONLY_COMMANDS = frozenset({
    "/system/identity/print",
    "/system/resource/print",
    "/system/routerboard/print",
    "/interface/print",
    "/ip/address/print",
    "/ip/route/print",
    "/ip/service/print",
    "/ip/arp/print",
    "/ip/dhcp-server/lease/print",
    "/ip/neighbor/print",
    "/interface/bridge/host/print",
    "/interface/bridge/port/print",
})

class RouterOSError(Exception):
    """RouterOS API connection, protocol, or authentication error."""

def encode_length(length: int) -> bytes:
    if length < 0:
        raise ValueError("Length cannot be negative")
    if length < 0x80:
        return bytes([length])
    if length < 0x4000:
        return bytes([(length >> 8) | 0x80, length & 0xff])
    if length < 0x200000:
        return bytes([(length >> 16) | 0xc0, (length >> 8) & 0xff, length & 0xff])
    if length < 0x10000000:
        return bytes([(length >> 24) | 0xe0, (length >> 16) & 0xff,
                      (length >> 8) & 0xff, length & 0xff])
    return b"\xf0" + length.to_bytes(4, "big")

def decode_length(sock) -> int:
    first = sock.recv(1)
    if not first:
        raise RouterOSError("Router closed the API connection.")
    b = first[0]
    if b < 0x80:
        return b
    if b < 0xc0:
        rest = _recv_exact(sock, 1)
        return ((b & 0x3f) << 8) + rest[0]
    if b < 0xe0:
        rest = _recv_exact(sock, 2)
        return ((b & 0x1f) << 16) + int.from_bytes(rest, "big")
    if b < 0xf0:
        rest = _recv_exact(sock, 3)
        return ((b & 0x0f) << 24) + int.from_bytes(rest, "big")
    return int.from_bytes(_recv_exact(sock, 4), "big")

def _recv_exact(sock, count: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < count:
        part = sock.recv(count - len(chunks))
        if not part:
            raise RouterOSError("Unexpected end of RouterOS API response.")
        chunks.extend(part)
    return bytes(chunks)

def encode_sentence(words: Iterable[str]) -> bytes:
    payload = bytearray()
    for word in words:
        raw = str(word).encode("utf-8")
        payload.extend(encode_length(len(raw)))
        payload.extend(raw)
    payload.extend(b"\x00")
    return bytes(payload)

def read_sentence(sock) -> list[str]:
    words = []
    while True:
        size = decode_length(sock)
        if size == 0:
            return words
        words.append(_recv_exact(sock, size).decode("utf-8", errors="replace"))

def parse_sentence(words: list[str]) -> dict:
    result = {"type": words[0] if words else ""}
    for word in words[1:]:
        if word.startswith("=") and "=" in word[1:]:
            key, value = word[1:].split("=", 1)
            result[key] = value
    return result

def validate_router_host(host: str) -> str:
    """Accept only a private IPv4 literal; do not resolve arbitrary hostnames."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("Router host must be a private IPv4 address.") from exc
    if (address.version != 4 or not address.is_private or address.is_global or
            address.is_loopback or address.is_link_local or address.is_multicast or
            address.is_unspecified or address.is_reserved):
        raise ValueError("Router host must be a private LAN IPv4 address.")
    return str(address)

def validate_router_port(port: int) -> int:
    """Only the standard RouterOS API-SSL listener is permitted."""
    try:
        value = int(port)
    except (TypeError, ValueError) as exc:
        raise ValueError("RouterOS API-SSL port must be 8729.") from exc
    if value != DEFAULT_PORT:
        raise ValueError("Only the RouterOS API-SSL port 8729 is permitted.")
    return value

def classify_neighbor_observation(platform: str = "", board: str = "",
                                 identity: str = "") -> tuple[str, float, list[str]]:
    """Classify only explicit vendor/model hints advertised by RouterOS neighbors."""
    values = " ".join((platform, board, identity)).strip().lower()
    evidence = [value for value in (platform, board, identity) if value]
    if "mikrotik" in values or "routeros" in values:
        return "MikroTik / RouterOS", 0.98, evidence
    if "ubiquiti" in values or "unifi" in values:
        return "Ubiquiti / UniFi network device", 0.92, evidence
    if "cisco" in values:
        return "Cisco network device", 0.92, evidence
    if "huawei" in values:
        return "Huawei network device", 0.90, evidence
    if "aruba" in values:
        return "Aruba network device", 0.90, evidence
    return "غير محدد — بيانات الجار لا تكفي", 0.0, evidence
def _valid_unicast_mac(value: str) -> str:
    """Normalize a real individual MAC before using bridge-table identity."""
    mac = str(value or "").strip().replace("-", ":").lower()
    if not re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", mac):
        return ""
    octets = bytes(int(part, 16) for part in mac.split(":"))
    if not any(octets) or all(part == 0xff for part in octets) or octets[0] & 0x01:
        return ""
    return mac


def merge_bridge_host_observations(devices: list[dict], bridge_hosts: list[dict]) -> list[dict]:
    """Retain learned bridge MACs even when ARP/DHCP has no IP for them."""
    by_mac = {}
    for device in devices:
        mac = _valid_unicast_mac(device.get("mac", ""))
        if mac:
            device["mac"] = mac
            by_mac[mac] = device
    for row in bridge_hosts:
        mac = _valid_unicast_mac(row.get("mac-address", ""))
        if not mac:
            continue
        item = by_mac.get(mac)
        if item is None:
            item = {"ip": "", "mac": mac, "interface": row.get("on-interface", ""),
                    "hostname": "", "source": "Bridge table", "reachable": None}
            devices.append(item)
            by_mac[mac] = item
        elif "Bridge table" not in item.get("source", ""):
            item["source"] = (item.get("source", "") + " + Bridge table").strip(" +")
        item["bridge"] = row.get("bridge", "") or item.get("bridge", "")
        item["bridge_port"] = row.get("on-interface", "") or item.get("bridge_port", "")
        item["vlan_id"] = row.get("vid", "") or item.get("vlan_id", "")
        item["bridge_host_flags"] = row.get("flags", "")
    return devices

def enrich_bridge_port_details(devices: list[dict], bridge_ports: list[dict]) -> list[dict]:
    """Attach configured bridge-port facts to devices learned on those ports."""
    ports = {}
    for row in bridge_ports:
        name = row.get("interface", "")
        if name:
            ports[name] = row
    for device in devices:
        name = device.get("bridge_port", "")
        port = ports.get(name)
        if not port:
            continue
        device["bridge_port_bridge"] = port.get("bridge", "")
        device["bridge_port_pvid"] = port.get("pvid", "")
        device["bridge_port_hw"] = port.get("hw", "")
        device["bridge_port_edge"] = port.get("edge", "")
        device["bridge_port_disabled"] = port.get("disabled", "")
        device["bridge_port_role"] = port.get("role", "")
    return devices

class RouterOSClient:
    """Small read-only RouterOS API client. Use API-SSL and a trusted cert."""

    def __init__(self, host: str, username: str, password: str, *,
                 port: int = DEFAULT_PORT, timeout: float = 5.0,
                 ssl_context: ssl.SSLContext | None = None):
        if not host or not username or not password:
            raise ValueError("Host, username and password are required.")
        host = validate_router_host(host)
        port = validate_router_port(port)
        self.host, self.username, self.password = host, username, password
        self.port, self.timeout = port, timeout
        self.ssl_context = ssl_context or ssl.create_default_context()

    def _read_reply(self, sock) -> list[dict]:
        rows = []
        while True:
            sentence = read_sentence(sock)
            if not sentence:
                continue
            item = parse_sentence(sentence)
            kind = item.get("type")
            if kind == "!re":
                rows.append(item)
            elif kind == "!trap":
                raise RouterOSError(item.get("message", "RouterOS API command failed."))
            elif kind == "!fatal":
                raise RouterOSError(item.get("message", "RouterOS API fatal error."))
            elif kind == "!done":
                return rows

    def connect(self):
        raw = socket.create_connection((self.host, self.port), timeout=self.timeout)
        try:
            raw.settimeout(self.timeout)
            sock = self.ssl_context.wrap_socket(raw, server_hostname=self.host)
            sock.sendall(encode_sentence(["/login", f"=name={self.username}",
                                          f"=password={self.password}"]))
            self._read_reply(sock)
            return sock
        except Exception:
            raw.close()
            raise

    def read(self, command: str) -> list[dict]:
        if command not in READ_ONLY_COMMANDS:
            raise ValueError("Only approved read-only RouterOS commands are permitted.")
        sock = self.connect()
        try:
            sock.sendall(encode_sentence([command]))
            return self._read_reply(sock)
        finally:
            sock.close()

    def inventory(self) -> dict:
        # Each request uses a fresh authenticated TLS connection. This keeps
        # session handling simple and ensures no credentials are persisted.
        result = {}
        for key, command in (
            ("identity", "/system/identity/print"),
            ("resource", "/system/resource/print"),
            ("routerboard", "/system/routerboard/print"),
            ("interfaces", "/interface/print"),
            ("addresses", "/ip/address/print"),
            ("routes", "/ip/route/print"),
            ("services", "/ip/service/print"),
            ("arp", "/ip/arp/print"),
            ("dhcp_leases", "/ip/dhcp-server/lease/print"),
            ("neighbors", "/ip/neighbor/print"),
            ("bridge_hosts", "/interface/bridge/host/print"),
            ("bridge_ports", "/interface/bridge/port/print"),
        ):
            result[key] = self.read(command)
        version = ""
        if result["resource"]:
            version = result["resource"][0].get("version", "")
        # Merge RouterOS ARP and DHCP tables into a deduplicated, read-only device list.
        discovered = {}
        for row in result.get("arp", []):
            address = row.get("address")
            if not address:
                continue
            discovered[address] = {
                "ip": address, "mac": row.get("mac-address", ""),
                "interface": row.get("interface", ""), "hostname": "",
                "source": "ARP", "reachable": row.get("complete") == "true",
            }
        for row in result.get("dhcp_leases", []):
            address = row.get("address")
            if not address:
                continue
            item = discovered.setdefault(address, {
                "ip": address, "mac": row.get("mac-address", ""),
                "interface": row.get("interface", ""), "hostname": row.get("host-name", ""),
                "source": "DHCP", "reachable": row.get("status") == "bound",
            })
            item["mac"] = item.get("mac") or row.get("mac-address", "")
            item["hostname"] = row.get("host-name") or item.get("hostname", "")
            item["source"] = "ARP + DHCP" if item["source"] == "ARP" else "DHCP"
            item["lease_status"] = row.get("status", "")
        # Enrich ARP/DHCP devices with RouterOS neighbor discovery (MNDP/LLDP)
        # and bridge forwarding-table data. These are observations, not guesses.
        by_mac = {item.get("mac", "").lower(): item for item in discovered.values()
                  if item.get("mac")}
        for row in result.get("neighbors", []):
            address = row.get("address", "")
            mac = row.get("mac-address", "").lower()
            item = discovered.get(address) if address else None
            if item is None and mac:
                item = by_mac.get(mac)
            if item is None and (address or mac):
                item = {
                    "ip": address, "mac": row.get("mac-address", ""),
                    "interface": row.get("interface", ""), "hostname": "",
                    "source": "Neighbor discovery", "reachable": bool(address),
                }
                discovered[address or "mac:" + mac] = item
                if mac:
                    by_mac[mac] = item
            if item is not None:
                item["neighbor_identity"] = row.get("identity", "")
                item["neighbor_platform"] = row.get("platform", "")
                item["neighbor_version"] = row.get("version", "")
                item["neighbor_board"] = row.get("board", "")
                kind, confidence, evidence = classify_neighbor_observation(
                    row.get("platform", ""), row.get("board", ""), row.get("identity", ""))
                if confidence:
                    item["device_type"] = kind
                    item["classification_confidence"] = confidence
                    item["classification_evidence"] = evidence
                item["interface"] = item.get("interface") or row.get("interface", "")
                item["hostname"] = item.get("hostname") or row.get("identity", "")
                item["source"] = item["source"] + " + Neighbor discovery"

        bridge_devices = merge_bridge_host_observations(
            list(discovered.values()), result.get("bridge_hosts", []))
        enrich_bridge_port_details(bridge_devices, result.get("bridge_ports", []))
        result["devices"] = bridge_devices
        result["arp_count"] = len(result.get("arp", []))
        result["dhcp_lease_count"] = len(result.get("dhcp_leases", []))
        result["neighbor_count"] = len(result.get("neighbors", []))
        result["bridge_host_count"] = len(result.get("bridge_hosts", []))
        result["routeros_family"] = "7" if version.startswith("7") else (
            "6.49" if version.startswith("6.49") else "unknown")
        result["read_only"] = True
        return result

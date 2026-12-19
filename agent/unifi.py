"""Read-only UniFi Network API adapter for UniFi OS consoles (UDM/UDM Pro).

Uses HTTPS with normal certificate verification. Credentials and session cookies
exist only in memory for the lifetime of this client. No write endpoints exist.
"""
from __future__ import annotations

import http.cookiejar
import ipaddress
import json
import ssl
import urllib.error
import urllib.request


class UniFiError(Exception):
    """UniFi connection, authentication, or API error."""


def validate_controller_host(host: str) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("UniFi controller must be a private IPv4 address.") from exc
    if (address.version != 4 or not address.is_private or address.is_global or
            address.is_loopback or address.is_link_local or address.is_multicast or
            address.is_unspecified or address.is_reserved):
        raise ValueError("UniFi controller must be a private LAN IPv4 address.")
    return str(address)


class UniFiClient:
    """Small UniFi OS client. Supports inventory reads only."""

    def __init__(self, host: str, username: str, password: str, *,
                 site: str = "default", timeout: float = 8.0,
                 ssl_context: ssl.SSLContext | None = None):
        self.host = validate_controller_host(host)
        if not username or not password:
            raise ValueError("UniFi username and password are required.")
        if not site or len(site) > 64 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in site):
            raise ValueError("Invalid UniFi site name.")
        self.username, self.password = username, password
        self.site, self.timeout = site, timeout
        self.jar = http.cookiejar.CookieJar()
        self.context = ssl_context or ssl.create_default_context()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.HTTPSHandler(context=self.context),
        )
        self._authenticated = False

    def _request(self, path: str, *, payload: dict | None = None) -> dict | list:
        url = f"https://{self.host}{path}"
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url, data=data, method="GET" if data is None else "POST",
            headers={"Accept": "application/json", "Content-Type": "application/json",
                     "User-Agent": "NETSORA-AI/0.1"},
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(2_000_000)
                if len(raw) >= 2_000_000:
                    raise UniFiError("UniFi response exceeded the size limit.")
                parsed = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise UniFiError(f"UniFi API returned HTTP {exc.code}.") from exc
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise UniFiError("Cannot connect to UniFi over verified HTTPS. Check reachability and certificate trust.") from exc
        if isinstance(parsed, dict) and parsed.get("meta", {}).get("rc") == "error":
            raise UniFiError("UniFi API rejected the request.")
        return parsed

    def login(self) -> None:
        self._request("/api/auth/login", payload={
            "username": self.username, "password": self.password,
            "rememberMe": False,
        })
        self._authenticated = True

    def _get_data(self, path: str) -> list[dict]:
        result = self._request(path)
        if not isinstance(result, dict):
            raise UniFiError("Unexpected UniFi API response.")
        data = result.get("data", [])
        if not isinstance(data, list):
            raise UniFiError("Unexpected UniFi inventory format.")
        return [item for item in data if isinstance(item, dict)]

    @staticmethod
    def _sanitize(rows: list[dict], allowed: tuple[str, ...]) -> list[dict]:
        return [{key: row[key] for key in allowed if key in row
                 and isinstance(row[key], (str, int, float, bool, type(None)))}
                for row in rows]

    def inventory(self) -> dict:
        if not self._authenticated:
            self.login()
        prefix = f"/proxy/network/api/s/{self.site}"
        devices = self._get_data(prefix + "/stat/device")
        clients = self._get_data(prefix + "/stat/sta")
        health = self._get_data(prefix + "/stat/health")
        return {
            "controller": self.host,
            "platform": "UniFi Network API / UniFi OS",
            "site": self.site,
            "devices": self._sanitize(devices, ("_id", "mac", "name", "model", "type", "state", "ip", "version", "adopted", "uptime", "num_sta")),
            "clients": self._sanitize(clients, ("mac", "hostname", "ip", "name", "network", "essid", "signal", "is_wired", "uptime", "last_seen")),
            "health": self._sanitize(health, ("subsystem", "status", "num_adopted", "num_disconnected", "num_pending", "num_disabled", "num_user", "num_guest", "num_iot", "num_sta")),
            "read_only": True,
            "credential_storage": "none",
        }

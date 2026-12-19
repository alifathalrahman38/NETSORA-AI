"""Read-only local MikroTik agent for NETSORA AI.

This prototype is intended for a trusted LAN or private VPN only. It is not a
public cloud connector and must never be exposed directly to the Internet.
"""
import hmac
import os
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from routeros_api import RouterOsApiPool

load_dotenv()

app = FastAPI(
    title="NETSORA AI Local Agent",
    version="0.2.0",
    description="Read-only MikroTik monitoring API for RouterOS 6.49 and 7.",
)

TOKEN = os.environ.get("NETSORA_AGENT_TOKEN", "")
ROUTER_HOST = os.environ.get("MIKROTIK_HOST", "")
ROUTER_USER = os.environ.get("MIKROTIK_USER", "")
ROUTER_PASSWORD = os.environ.get("MIKROTIK_PASSWORD", "")
ROUTER_PORT = int(os.environ.get("MIKROTIK_API_PORT", "8728"))


def authorize(authorization: str | None) -> None:
    if not TOKEN:
        raise HTTPException(status_code=503, detail="Agent token is not configured")
    expected = f"Bearer {TOKEN}"
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")


def router_snapshot() -> dict[str, Any]:
    """Read a bounded set of RouterOS resources in one authenticated session."""
    if not all([ROUTER_HOST, ROUTER_USER, ROUTER_PASSWORD]):
        raise HTTPException(
            status_code=503,
            detail="Router connection settings are incomplete",
        )

    pool = None
    try:
        pool = RouterOsApiPool(
            host=ROUTER_HOST,
            username=ROUTER_USER,
            password=ROUTER_PASSWORD,
            port=ROUTER_PORT,
            plaintext_login=True,
            use_ssl=False,
        )
        api = pool.get_api()

        def read(path: str) -> list[dict[str, Any]]:
            try:
                return api.get_resource(path).get()
            except Exception:
                # Some RouterOS builds or restricted accounts may not expose
                # every optional resource. Keep the rest of the snapshot usable.
                return []

        identity_rows = read("/system/identity")
        resource_rows = read("/system/resource")
        routerboard_rows = read("/system/routerboard")
        interfaces = read("/interface")
        addresses = read("/ip/address")
        routes = read("/ip/route")
        arp_rows = read("/ip/arp")
        dhcp_leases = read("/ip/dhcp-server/lease")

        identity = identity_rows[0] if identity_rows else {}
        resource = resource_rows[0] if resource_rows else {}
        board = routerboard_rows[0] if routerboard_rows else {}

        interface_summary = []
        for item in interfaces:
            interface_summary.append({
                "name": item.get("name"),
                "type": item.get("type"),
                "running": item.get("running") == "true",
                "disabled": item.get("disabled") == "true",
                "rx_bytes": item.get("rx-byte"),
                "tx_bytes": item.get("tx-byte"),
                "rx_packets": item.get("rx-packet"),
                "tx_packets": item.get("tx-packet"),
                "link_downs": item.get("link-downs"),
            })

        default_routes = [
            {
                "gateway": route.get("gateway"),
                "active": route.get("active") == "true",
                "distance": route.get("distance"),
                "disabled": route.get("disabled") == "true",
            }
            for route in routes
            if route.get("dst-address") in ("0.0.0.0/0", "::/0")
        ]

        return {
            "identity": identity,
            "resource": resource,
            "routerboard": board,
            "interfaces": interface_summary,
            "addresses": [
                {
                    "address": row.get("address"),
                    "network": row.get("network"),
                    "interface": row.get("interface"),
                    "disabled": row.get("disabled") == "true",
                }
                for row in addresses
            ],
            "default_routes": default_routes,
            "arp_count": len(arp_rows),
            "dhcp_lease_count": len(dhcp_leases),
            "read_only": True,
        }
    except HTTPException:
        raise
    except Exception:
        # Do not expose credentials, host details, or raw library exceptions.
        raise HTTPException(
            status_code=502,
            detail="Could not read data from MikroTik; check LAN reachability and API access",
        )
    finally:
        if pool is not None:
            try:
                pool.disconnect()
            except Exception:
                pass


def build_diagnostics(snapshot: dict[str, Any]) -> list[dict[str, str]]:
    """Generate explainable indicators; these are not active network tests."""
    findings: list[dict[str, str]] = []
    resource = snapshot.get("resource", {})

    try:
        cpu = float(resource.get("cpu-load", 0))
        if cpu >= 85:
            findings.append({
                "severity": "warning",
                "code": "HIGH_CPU",
                "message": f"استخدام المعالج مرتفع ({cpu:.0f}%). راجع العمليات والضغط على الراوتر.",
            })
    except (TypeError, ValueError):
        pass

    try:
        total = int(resource.get("total-memory", 0))
        free = int(resource.get("free-memory", 0))
        if total > 0:
            used_percent = (total - free) * 100 / total
            if used_percent >= 90:
                findings.append({
                    "severity": "warning",
                    "code": "LOW_MEMORY",
                    "message": f"الذاكرة المستخدمة تقارب {used_percent:.0f}%. راجع الاستهلاك.",
                })
    except (TypeError, ValueError):
        pass

    down = [
        item["name"]
        for item in snapshot.get("interfaces", [])
        if not item.get("running") and not item.get("disabled")
    ]
    if down:
        findings.append({
            "severity": "info",
            "code": "INTERFACE_DOWN",
            "message": "واجهات غير معطلة لكنها لا تعرض حالة تشغيل: " + ", ".join(down[:12]),
        })

    active_default = any(
        route.get("active") and not route.get("disabled")
        for route in snapshot.get("default_routes", [])
    )
    if not active_default:
        findings.append({
            "severity": "warning",
            "code": "NO_ACTIVE_DEFAULT_ROUTE",
            "message": "لم يتم العثور على مسار افتراضي نشط. تحقق من إعدادات WAN والتوجيه.",
        })

    if not findings:
        findings.append({
            "severity": "ok",
            "code": "NO_BASIC_ALERTS",
            "message": "لم تظهر مؤشرات تحذير أساسية في البيانات المقروءة. هذا لا يغني عن اختبار الإنترنت الفعلي.",
        })
    return findings


@app.get("/health")
def health(authorization: str | None = Header(default=None)):
    authorize(authorization)
    return {"ok": True, "service": "netsora-local-agent", "version": app.version}


@app.get("/api/router/overview")
def router_overview(authorization: str | None = Header(default=None)):
    authorize(authorization)
    snapshot = router_snapshot()
    return {
        "identity": snapshot["identity"],
        "resource": snapshot["resource"],
        "routerboard": snapshot["routerboard"],
        "interfaces": snapshot["interfaces"],
        "read_only": True,
    }


@app.get("/api/router/diagnostics")
def router_diagnostics(authorization: str | None = Header(default=None)):
    authorize(authorization)
    snapshot = router_snapshot()
    return {
        "router": snapshot["identity"].get("name", "MikroTik"),
        "version": snapshot["resource"].get("version"),
        "findings": build_diagnostics(snapshot),
        "summary": {
            "interfaces_total": len(snapshot["interfaces"]),
            "interfaces_running": sum(
                1 for item in snapshot["interfaces"] if item["running"]
            ),
            "default_routes_active": sum(
                1 for item in snapshot["default_routes"] if item["active"]
            ),
            "arp_entries": snapshot["arp_count"],
            "dhcp_leases": snapshot["dhcp_lease_count"],
        },
        "read_only": True,
        "note": "تشخيص مبني على بيانات الراوتر فقط؛ لا يتم إرسال ping أو تغيير أي إعداد.",
    }


@app.get("/api/router/devices")
def router_devices(authorization: str | None = Header(default=None)):
    """Return devices already visible in RouterOS ARP and DHCP lease tables."""
    authorize(authorization)
    snapshot = router_snapshot()
    # Re-read only the device tables in one session so no raw credentials leave the agent.
    pool = None
    try:
        pool = RouterOsApiPool(
            host=ROUTER_HOST,
            username=ROUTER_USER,
            password=ROUTER_PASSWORD,
            port=ROUTER_PORT,
            plaintext_login=True,
            use_ssl=False,
        )
        api = pool.get_api()
        arp_rows = api.get_resource("/ip/arp").get()
        lease_rows = api.get_resource("/ip/dhcp-server/lease").get()
        devices: dict[str, dict[str, Any]] = {}

        for row in arp_rows:
            address = row.get("address")
            if not address:
                continue
            devices[address] = {
                "ip": address,
                "mac": row.get("mac-address"),
                "interface": row.get("interface"),
                "hostname": None,
                "source": "arp",
                "reachable": row.get("complete") == "true",
            }

        for row in lease_rows:
            address = row.get("address")
            if not address:
                continue
            item = devices.setdefault(address, {
                "ip": address,
                "mac": row.get("mac-address"),
                "interface": row.get("interface"),
                "hostname": row.get("host-name"),
                "source": "dhcp",
                "reachable": row.get("status") == "bound",
            })
            item["mac"] = item.get("mac") or row.get("mac-address")
            item["hostname"] = row.get("host-name") or item.get("hostname")
            item["source"] = "arp+dhcp" if item["source"] == "arp" else "dhcp"
            item["lease_status"] = row.get("status")
            item["server"] = row.get("server")

        return {
            "devices": list(devices.values()),
            "count": len(devices),
            "discovery_method": "RouterOS ARP and DHCP tables",
            "read_only": True,
            "note": "هذه الأجهزة التي ظهرت في جداول الراوتر فقط؛ ليست عملية مسح نشطة لكل الشبكة.",
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Could not read RouterOS ARP/DHCP device tables",
        )
    finally:
        if pool is not None:
            try:
                pool.disconnect()
            except Exception:
                pass


@app.get("/api/router/interfaces")
def router_interfaces(authorization: str | None = Header(default=None)):
    authorize(authorization)
    snapshot = router_snapshot()
    return {"interfaces": snapshot["interfaces"], "read_only": True}

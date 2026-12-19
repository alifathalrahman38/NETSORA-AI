import os
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from dotenv import load_dotenv

load_dotenv()
from routeros_api import RouterOsApiPool

app = FastAPI(title="NETSORA AI Local Agent", version="0.1.0")

TOKEN = os.environ.get("NETSORA_AGENT_TOKEN", "")
ROUTER_HOST = os.environ.get("MIKROTIK_HOST", "")
ROUTER_USER = os.environ.get("MIKROTIK_USER", "")
ROUTER_PASSWORD = os.environ.get("MIKROTIK_PASSWORD", "")
ROUTER_PORT = int(os.environ.get("MIKROTIK_API_PORT", "8728"))


def authorize(authorization: str | None) -> None:
    if not TOKEN:
        raise HTTPException(status_code=503, detail="Agent token is not configured")
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")


def router_resource(path: str) -> list[dict[str, Any]]:
    if not all([ROUTER_HOST, ROUTER_USER, ROUTER_PASSWORD]):
        raise HTTPException(status_code=503, detail="Router connection settings are incomplete")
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
        return api.get_resource(path).get()
    except Exception:
        # Do not return raw library exceptions; they may reveal internal details.
        raise HTTPException(status_code=502, detail="Could not read data from MikroTik")
    finally:
        if pool is not None:
            try:
                pool.disconnect()
            except Exception:
                pass


@app.get("/health")
def health(authorization: str | None = Header(default=None)):
    authorize(authorization)
    return {"ok": True, "service": "netsora-local-agent", "version": "0.1.0"}


@app.get("/api/router/overview")
def router_overview(authorization: str | None = Header(default=None)):
    authorize(authorization)
    identity = router_resource("/system/identity")
    resources = router_resource("/system/resource")
    interfaces = router_resource("/interface")
    return {
        "identity": identity[0] if identity else {},
        "resource": resources[0] if resources else {},
        "interfaces": [
            {
                "name": item.get("name"),
                "type": item.get("type"),
                "running": item.get("running") == "true",
                "disabled": item.get("disabled") == "true",
            }
            for item in interfaces
        ],
        "read_only": True,
    }

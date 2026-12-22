"""Approval-gated, narrowly allowlisted device management actions.

Only actions declared here can be proposed or executed. Proposals are short-lived,
single-use, bind to the target host and account, and never retain passwords.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Any

from routeros import RouterOSClient, encode_sentence

PROPOSAL_TTL_SECONDS = 180
_PENDING: dict[str, dict[str, Any]] = {}
_LOCK = threading.RLock()
_ACTIONS = {
    "routeros.identity.rename": {
        "title": "تغيير اسم الراوتر",
        "risk": "low",
        "description": "تغيير اسم الهوية الظاهر في RouterOS فقط؛ لا يغيّر التوجيه أو المنافذ.",
    },
    "routeros.interface.set_comment": {
        "title": "تعديل وصف الواجهة",
        "risk": "low",
        "description": "تغيير حقل التعليق للواجهة المحددة فقط؛ لا يغيّر حالة المنفذ أو حركته.",
    },
}


def management_catalog() -> list[dict]:
    return [{"id": key, **value, "approval_required": True,
             "rollback_available": True, "status": "implemented"}
            for key, value in _ACTIONS.items()]


def _clean_text(value: Any, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValueError(field + " must be text.")
    value = value.strip()
    if not value or len(value) > max_length or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Invalid " + field + ".")
    return value


def _read_before(client: RouterOSClient, action: str, params: dict) -> dict:
    if action == "routeros.identity.rename":
        rows = client.read("/system/identity/print")
        if not rows:
            raise RuntimeError("Router identity could not be read.")
        return {"name": rows[0].get("name", "")}
    if action == "routeros.interface.set_comment":
        rows = client.read("/interface/print")
        matches = [row for row in rows if row.get("name") == params["interface"]]
        if len(matches) != 1 or not matches[0].get(".id"):
            raise ValueError("The exact interface was not found or has no stable RouterOS ID.")
        return {"interface": params["interface"], "id": matches[0][".id"],
                "comment": matches[0].get("comment", "")}
    raise ValueError("This management action is not implemented.")


def _send_write(client: RouterOSClient, words: list[str]) -> None:
    sock = client.connect()
    try:
        sock.sendall(encode_sentence(words))
        client._read_reply(sock)
    finally:
        sock.close()


def _apply(client: RouterOSClient, action: str, params: dict, previous: dict) -> None:
    if action == "routeros.identity.rename":
        _send_write(client, ["/system/identity/set", "=name=" + params["name"]])
        return
    if action == "routeros.interface.set_comment":
        _send_write(client, ["/interface/set", "=.id=" + previous["id"],
                             "=comment=" + params["comment"]])
        return
    raise ValueError("This management action is not implemented.")


def _read_after(client: RouterOSClient, action: str, previous: dict) -> dict:
    if action == "routeros.identity.rename":
        rows = client.read("/system/identity/print")
        return {"name": rows[0].get("name", "") if rows else ""}
    if action == "routeros.interface.set_comment":
        rows = client.read("/interface/print")
        matches = [row for row in rows if row.get(".id") == previous["id"]]
        return {"interface": previous["interface"],
                "comment": matches[0].get("comment", "") if matches else ""}
    raise ValueError("This management action is not implemented.")


def _audit(target: str, action: str, outcome: str, verified: bool) -> None:
    root = os.environ.get("LOCALAPPDATA")
    base = Path(root) / "NETSORA AI" if root else Path.home() / ".local" / "share" / "netsora-ai"
    try:
        base.mkdir(parents=True, exist_ok=True)
        path = base / "management-audit.jsonl"
        if path.exists() and path.stat().st_size > 2 * 1024 * 1024:
            path.replace(base / "management-audit.previous.jsonl")
        record = {"at": int(time.time()), "target": target, "action": action,
                  "outcome": outcome, "verified": bool(verified)}
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=True) + "\n")
    except OSError:
        # Audit failure must not expose secrets or change the execution result.
        pass


def propose_routeros_action(host: str, username: str, password: str,
                            action: str, params: dict) -> dict:
    if action not in _ACTIONS:
        raise ValueError("This action is not available for the selected connector.")
    if not isinstance(params, dict):
        raise ValueError("Action parameters must be an object.")
    if action == "routeros.identity.rename":
        clean = {"name": _clean_text(params.get("name"), "router identity", 64)}
    else:
        clean = {
            "interface": _clean_text(params.get("interface"), "interface name", 128),
            "comment": _clean_text(params.get("comment"), "interface comment", 255),
        }
    client = RouterOSClient(host, username, password, timeout=5.0)
    before = _read_before(client, action, clean)
    if action == "routeros.identity.rename" and before.get("name") == clean["name"]:
        raise ValueError("The router already has this identity.")
    if action == "routeros.interface.set_comment" and before.get("comment", "") == clean["comment"]:
        raise ValueError("The interface already has this comment.")
    proposal_id = secrets.token_urlsafe(32)
    expires = int(time.time()) + PROPOSAL_TTL_SECONDS
    with _LOCK:
        now = time.time()
        for key in [key for key, item in _PENDING.items() if item["expires"] <= now]:
            _PENDING.pop(key, None)
        while len(_PENDING) >= 128:
            oldest = min(_PENDING, key=lambda key: _PENDING[key]["created"])
            _PENDING.pop(oldest, None)
        _PENDING[proposal_id] = {
            "host": client.host, "username": username, "action": action,
            "params": clean, "before": before, "expires": expires,
            "created": now, "state": "pending",
        }
    field = "name" if action == "routeros.identity.rename" else "comment"
    return {
        "proposal_id": proposal_id,
        "adapter": "RouterOS API-SSL",
        "target": client.host,
        "action": action,
        "title": _ACTIONS[action]["title"],
        "risk": _ACTIONS[action]["risk"],
        "description": _ACTIONS[action]["description"],
        "change": {"field": field, "before": before.get(field, ""),
                   "after": clean[field]},
        "rollback": {"available": True, "value": before.get(field, "")},
        "approval_required": True,
        "expires_in_seconds": PROPOSAL_TTL_SECONDS,
        "note": "لم يتم تنفيذ أي تغيير. هذه معاينة فقط؛ التنفيذ يحتاج موافقتك الصريحة.",
    }


def execute_approved_action(proposal_id: str, host: str, username: str,
                            password: str) -> dict:
    if not isinstance(proposal_id, str) or not (32 <= len(proposal_id) <= 128):
        raise ValueError("Invalid or expired approval token.")
    with _LOCK:
        proposal = _PENDING.get(proposal_id)
        if proposal is None or proposal["expires"] <= time.time():
            _PENDING.pop(proposal_id, None)
            raise ValueError("Approval expired or already used. Create a new preview.")
        if proposal["host"] != host or proposal["username"] != username:
            raise ValueError("Approval is bound to the original router and account.")
        # Consume before the first write to prevent concurrent/replayed execution.
        proposal["state"] = "executing"
        _PENDING.pop(proposal_id, None)

    action, params, before = proposal["action"], proposal["params"], proposal["before"]
    client = RouterOSClient(host, username, password, timeout=5.0)
    try:
        current = _read_before(client, action, params)
        if current != before:
            raise ValueError("The device changed after preview. Create a fresh proposal before applying.")
        _apply(client, action, params, before)
        after = _read_after(client, action, before)
        expected_key = "name" if action == "routeros.identity.rename" else "comment"
        if after.get(expected_key) != params[expected_key]:
            # Best-effort rollback is restricted to the exact field captured in preview.
            rollback_params = {"name": before["name"]} if action == "routeros.identity.rename" else {
                "interface": params["interface"], "comment": before.get("comment", "")}
            try:
                _apply(client, action, rollback_params, before)
                rollback = _read_after(client, action, before)
                restored = rollback.get(expected_key) == before.get(expected_key, "")
            except Exception:
                restored = False
            raise RuntimeError("The router did not confirm the requested change; rollback " +
                               ("was verified." if restored else "could not be verified."))
        _audit(client.host, action, "success", True)
        return {
            "executed": True, "verified": True, "target": client.host,
            "action": action, "before": before.get(expected_key, ""),
            "after": after.get(expected_key, ""),
            "rollback_available": True,
            "note": "تم التنفيذ والتحقق بقراءة القيمة الجديدة من الراوتر.",
        }
    except Exception:
        _audit(client.host, action, "failed", False)
        raise

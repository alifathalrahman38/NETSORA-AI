"""Bounded, progress-reporting large-scope discovery jobs for authorized private IPv4 networks.

The job manager never expands a large network into a million-element address list.
It splits approved scopes into /21-or-smaller scan units and invokes the existing
safe scanner one unit at a time. Results are incremental and memory bounded.
"""
from __future__ import annotations
import ipaddress
import threading
import time
import uuid

MAX_SCOPE_ADDRESSES = 1_000_000
MAX_ACTIVE_JOBS = 2
MAX_RESULT_ROWS = 50_000
MAX_SCOPE_NETWORKS = 256
_jobs: dict[str, dict] = {}
_lock = threading.RLock()


def _validate_scope(cidrs):
    if not isinstance(cidrs, list) or not cidrs or len(cidrs) > MAX_SCOPE_NETWORKS:
        raise ValueError("أرسل من 1 إلى 256 نطاق IPv4 خاصاً.")
    networks = []
    total = 0
    for raw in cidrs:
        network = ipaddress.ip_network(str(raw), strict=False)
        address = network.network_address
        if (network.version != 4 or not network.is_private or address.is_loopback or
                address.is_link_local or address.is_multicast or address.is_unspecified or
                address.is_reserved):
            raise ValueError("يسمح فقط بنطاقات IPv4 الخاصة المصرح بها.")
        if any(network.overlaps(existing) for existing in networks):
            raise ValueError("النطاقات متداخلة؛ احذف التكرار أو النطاق الأوسع.")
        networks.append(network)
        # Count the actual hosts the scanner will visit. A wide CIDR is split
        # into /21 units, and each unit omits its own network/broadcast pair.
        if network.prefixlen < 21:
            unit_count = 1 << (21 - network.prefixlen)
            total += unit_count * 2046
        else:
            total += max(0, network.num_addresses - (2 if network.prefixlen < 31 else 0))
        if total > MAX_SCOPE_ADDRESSES:
            raise ValueError("تجاوز النطاق مليون عنوان قابل للفحص. قسّم المهمة إلى عمليات منفصلة.")
    units = []
    for network in networks:
        if network.prefixlen < 21:
            units.extend(str(part) for part in network.subnets(new_prefix=21))
        else:
            units.append(str(network))
    return units, total


def _public(job, offset=0, limit=500):
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("Invalid result offset.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError("Result page size must be between 1 and 1000.")
    with _lock:
        result = {k: v for k, v in job.items()
                  if k not in ("cancel_event", "thread", "devices")}
        rows = job["devices"]
        result["devices"] = rows[offset:offset + limit]
        result["devices_offset"] = offset
        result["devices_page_count"] = len(result["devices"])
        result["devices_stored"] = len(rows)
        result["devices_has_more"] = offset + len(result["devices"]) < len(rows)
        return result


def start_discovery_job(cidrs, scanner):
    units, total = _validate_scope(cidrs)
    with _lock:
        active = sum(1 for j in _jobs.values() if j["status"] == "running")
        if active >= MAX_ACTIVE_JOBS:
            raise ValueError("يوجد حد أقصى لمهمتي فحص متزامنتين على هذا Agent.")
        job_id = uuid.uuid4().hex
        job = {
            "job_id": job_id, "status": "queued", "total_addresses": total,
            "total_units": len(units), "completed_units": 0, "scanned_units": 0,
            "devices_found": 0, "devices": [], "truncated": False,
            "started_at": int(time.time()), "updated_at": int(time.time()),
            "current_cidr": None, "error": None,
            "cancel_event": threading.Event(), "thread": None,
        }
        _jobs[job_id] = job
        # Keep only the newest 20 completed/failed/cancelled job records.
        finished = [k for k, v in _jobs.items() if v["status"] in ("completed", "failed", "cancelled")]
        for old_id in finished[:-20]:
            _jobs.pop(old_id, None)

    def worker():
        with _lock:
            job["status"] = "running"
            job["updated_at"] = int(time.time())
        try:
            for cidr in units:
                if job["cancel_event"].is_set():
                    break
                with _lock:
                    job["current_cidr"] = cidr
                    job["updated_at"] = int(time.time())
                rows = scanner(cidr)
                with _lock:
                    job["scanned_units"] += 1
                    job["completed_units"] += 1
                    job["devices_found"] += len(rows)
                    remaining = MAX_RESULT_ROWS - len(job["devices"])
                    if remaining > 0:
                        job["devices"].extend(rows[:remaining])
                    if len(rows) > remaining:
                        job["truncated"] = True
                    job["updated_at"] = int(time.time())
            with _lock:
                job["status"] = "cancelled" if job["cancel_event"].is_set() else "completed"
                job["current_cidr"] = None
                job["updated_at"] = int(time.time())
        except Exception as exc:
            with _lock:
                job["status"] = "failed"
                job["error"] = str(exc)[:500]
                job["current_cidr"] = None
                job["updated_at"] = int(time.time())

    thread = threading.Thread(target=worker, name="netsora-discovery-" + job_id[:8], daemon=True)
    job["thread"] = thread
    thread.start()
    return _public(job)


def get_discovery_job(job_id, offset=0, limit=500):
    with _lock:
        job = _jobs.get(str(job_id))
        return _public(job, offset, limit) if job else None


def cancel_discovery_job(job_id):
    with _lock:
        job = _jobs.get(str(job_id))
        if not job:
            return None
        if job["status"] in ("completed", "failed", "cancelled"):
            return _public(job)
        job["cancel_event"].set()
        job["status"] = "cancelling"
        job["updated_at"] = int(time.time())
        return _public(job)

#!/usr/bin/env python3
"""NETSORA AI local discovery agent — safe, vendor-neutral LAN inventory MVP.
Python 3.10+, standard library only. Binds to loopback; scans at most one /21.
"""
from __future__ import annotations
import concurrent.futures, importlib.util, ipaddress, json, platform, re, socket, subprocess, time, struct, urllib.request
from routeros import RouterOSClient, validate_router_host, validate_router_port
from device_registry import merge_observations
from unifi import UniFiClient, validate_controller_host
from snmpv3 import SNMPv3Client, validate_snmp_target
from snmpv2c import SNMPv2cClient
from discovery_protocols import discover_multicast
from adapter_framework import DEFAULT_REGISTRY
from deployment_profiles import validate_profile
from credential_vault import CredentialVault, VaultUnavailable
from management_actions import management_catalog, propose_routeros_action, execute_approved_action
from ai_diagnostics import diagnose as ai_diagnose, detect_anomalies as ai_detect_anomalies
from large_scale_discovery import start_discovery_job, get_discovery_job, cancel_discovery_job
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

VERSION = "2.5.10"
AGENT_STARTED_AT = time.monotonic()
ALLOWED_ORIGINS = {"https://alifathalrahman38.github.io", "https://appassets.androidplatform.net", "http://localhost:8000", "http://127.0.0.1:8000"}
ALLOWED_HOSTS = {"127.0.0.1:8765", "localhost:8765", "127.0.0.1", "localhost"}
_CREDENTIAL_VAULT = None

def get_credential_vault():
    global _CREDENTIAL_VAULT
    if platform.system().lower() != "windows":
        raise VaultUnavailable("Windows DPAPI credential vault is available only on Windows.")
    if _CREDENTIAL_VAULT is None:
        _CREDENTIAL_VAULT = CredentialVault()
    return _CREDENTIAL_VAULT

PORTS = (21, 22, 23, 53, 80, 81, 443, 445, 554, 515, 631, 1883, 3389, 4370, 5000, 5001, 5900, 8000, 8001, 8080, 8081, 8443, 8883, 9000, 9100, 10000, 8291, 8728, 8729, 37777, 34567)

def ping(ip: str) -> bool:
    system = platform.system().lower()
    args = ["ping", "-n", "1", "-w", "700", ip] if system == "windows" else ["ping", "-c", "1", "-W", "1", ip]
    try:
        return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2.5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False

def arp_table() -> dict[str, str]:
    try:
        raw = subprocess.check_output(["arp", "-a"], text=True, errors="ignore", timeout=3)
    except (OSError, subprocess.SubprocessError):
        return {}
    found = {}
    for line in raw.splitlines():
        ip = re.search(r"(?<!\d)(\d{1,3}(?:\.\d{1,3}){3})(?!\d)", line)
        mac = re.search(r"(?i)([0-9a-f]{2}(?:[:-][0-9a-f]{2}){5})", line)
        if ip and mac:
            found[ip.group(1)] = mac.group(1).replace("-", ":").lower()
    return found

OUI = {
    "00:0C:42": "MikroTik", "2C:C8:1B": "MikroTik", "4C:5E:0C": "MikroTik",
    "18:E8:29": "Ubiquiti", "24:5A:4C": "Ubiquiti", "FC:EC:DA": "Ubiquiti",
    "F4:F2:6D": "TP-Link", "50:C7:BF": "TP-Link", "C0:06:C3": "TP-Link",
    "00:1B:11": "Huawei", "48:46:FB": "Huawei", "AC:CF:85": "Huawei",
    "00:1E:49": "Dell", "3C:2C:30": "Dell", "00:1A:A0": "HP",
    "3C:D9:2B": "HP", "00:50:56": "VMware", "00:15:5D": "Microsoft Hyper-V",
    "00:11:32": "Synology", "00:90:A9": "Axis", "00:40:8C": "Axis",
    "00:18:AE": "Hikvision", "C0:56:E3": "Hikvision",
    "A4:14:37": "Dahua", "3C:EF:8C": "Dahua", "DC:A6:32": "Raspberry Pi",
    "00:40:8C": "Axis", "AC:CC:8E": "Axis", "00:1D:C1": "Axis",
    "44:19:B6": "Hikvision", "BC:AD:28": "Hikvision",
    "80:7D:3A": "Hikvision", "C4:2F:90": "Hikvision",
    "00:12:16": "Dahua", "E0:50:8B": "Dahua",
    "00:1B:09": "Cisco", "00:25:84": "Cisco",
    "00:1E:58": "D-Link", "1C:7E:E5": "D-Link",
    "00:1B:2F": "Netgear", "20:E5:2A": "Netgear",
    "00:13:49": "TP-Link", "EC:08:6B": "TP-Link",
    "00:1D:AA": "Ubiquiti", "68:D7:9A": "Ubiquiti",
    "00:26:CB": "Apple", "F0:9F:C2": "Ubiquiti",
    "00:0A:F5": "Intel", "3C:52:82": "Intel"
}
def vendor_from_mac(mac: str) -> str:
    """Return a cautious OUI hint; randomized/local MACs cannot identify a vendor."""
    normalized = str(mac or "").strip().upper().replace("-", ":")
    if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", normalized):
        return "MAC غير صالح"
    first_octet = int(normalized[:2], 16)
    if first_octet & 0x01:
        return "MAC متعدد الإرسال — ليس عنوان جهاز فردي"
    if first_octet & 0x02:
        return "MAC خاص/عشوائي — لا يمكن تحديد الشركة"
    return OUI.get(normalized[:8], "غير معروف من MAC")

def classify(opened: list[int], hostname: str) -> tuple[str, float, str]:
    h = hostname.lower()
    if any(x in h for x in ("zkteco", "zk-", "anviz", "suprema", "biometric", "attendance", "finger")):
        return "جهاز حضور/بصمة محتمل", 0.94, "اسم الجهاز يحتوي على علامة مرتبطة بأجهزة الحضور؛ يلزم تأكيد الموديل"
    if 4370 in opened:
        return "جهاز حضور/بصمة محتمل", 0.82, "المنفذ 4370 شائع في بعض أجهزة الحضور؛ يلزم تأكيد الشركة/الموديل"
    if 8291 in opened or 8728 in opened or 8729 in opened:
        return "راوتر MikroTik محتمل", 0.96, "منافذ إدارة MikroTik"
    if 554 in opened or 37777 in opened or 34567 in opened:
        return "كاميرا IP أو NVR محتمل", 0.78, "منافذ فيديو"
    if 9100 in opened or 631 in opened or 515 in opened:
        return "طابعة محتملة", 0.88, "منفذ طباعة"
    if 3389 in opened or 445 in opened:
        return "كمبيوتر أو سيرفر محتمل", 0.76, "خدمات Windows"
    if 5000 in opened or 5001 in opened:
        return "NAS / سيرفر محتمل", 0.72, "منافذ تخزين"
    if any(x in h for x in ("nvr", "dvr", "camera", "ipc")):
        return "كاميرا IP أو NVR محتمل", 0.86, "اسم الجهاز يشير إلى كاميرا أو مسجل فيديو"
    if any(x in h for x in ("printer", "print")):
        return "طابعة محتملة", 0.70, "اسم الجهاز"
    if any(x in h for x in ("camera", "ipc", "nvr", "dvr")):
        return "كاميرا IP أو NVR محتمل", 0.72, "اسم الجهاز"
    if any(x in h for x in ("ap-", "access-point", "unifi")):
        return "نقطة وصول Wi-Fi محتملة", 0.68, "اسم الجهاز"
    if 22 in opened and (80 in opened or 443 in opened):
        return "جهاز شبكة مُدار أو سيرفر", 0.55, "SSH وواجهة ويب"
    if 80 in opened or 443 in opened:
        return "واجهة ويب — النوع غير مؤكد", 0.35, "واجهة ويب فقط"
    return "جهاز غير محدد", 0.15, "بصمة غير كافية"

def probe(ip: str) -> dict:
    opened = []
    for port in PORTS:
        try:
            with socket.create_connection((ip, port), timeout=0.22):
                opened.append(port)
        except OSError:
            pass
    try:
        hostname = socket.gethostbyaddr(ip)[0]
    except (OSError, socket.herror):
        hostname = ""
    return {"ip": ip, "hostname": hostname, "mac": "", "open_ports": opened,
            "type": "بانتظار مطابقة البصمة", "vendor": "غير معروف",
            "confidence": 0.0, "evidence": []}

def detect_local_networks() -> list[dict]:
    """Detect usable private IPv4 networks from local interfaces."""
    found = {}
    if platform.system().lower() == "windows":
        try:
            raw = subprocess.check_output(["ipconfig"], text=True, errors="ignore", timeout=4)
            pairs = re.findall(r"IPv4[^:\\r\\n]*:\\s*([0-9.]+).*?Subnet Mask[^:\\r\\n]*:\\s*([0-9.]+)", raw, re.I | re.S)
            for address, mask in pairs:
                try:
                    net = ipaddress.ip_network(f"{address}/{mask}", strict=False)
                    if net.version == 4 and net.is_private and net.prefixlen >= 21:
                        found[str(net)] = {"cidr": str(net), "local_ip": address, "interface": "Windows"}
                except ValueError:
                    continue
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            import fcntl
            for _, name in socket.if_nameindex():
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    packed = struct.pack("256s", name.encode()[:15])
                    address = socket.inet_ntoa(fcntl.ioctl(sock.fileno(), 0x8915, packed)[20:24])
                    mask = socket.inet_ntoa(fcntl.ioctl(sock.fileno(), 0x891B, packed)[20:24])
                    net = ipaddress.ip_network(f"{address}/{mask}", strict=False)
                    if net.version == 4 and net.is_private and net.prefixlen >= 21:
                        found[str(net)] = {"cidr": str(net), "local_ip": address, "interface": name}
                except (OSError, ValueError):
                    continue
                finally:
                    sock.close()
        except (ImportError, OSError):
            pass
    return sorted(found.values(), key=lambda row: (row["interface"], row["cidr"]))


def auto_detect_network() -> str:
    networks = detect_local_networks()
    if not networks:
        raise ValueError("لم أستطع تحديد شبكة IPv4 تلقائياً. تأكد أن Agent يعمل على جهاز متصل بالشبكة.")
    route_ip = ""
    try:
        probe_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe_sock.connect(("192.0.2.1", 80))
        route_ip = probe_sock.getsockname()[0]
        probe_sock.close()
    except OSError:
        pass
    selected = [row for row in networks if row["local_ip"] == route_ip]
    if len(selected) == 1:
        return selected[0]["cidr"]
    if len(networks) == 1:
        return networks[0]["cidr"]
    raise ValueError("تم العثور على أكثر من شبكة. اختر واجهة الشبكة المطلوبة.")


def validate_network(cidr: str):
    network = ipaddress.ip_network(cidr, strict=False)
    address = network.network_address
    if (network.version != 4 or not network.is_private or address.is_loopback or
            address.is_link_local or address.is_multicast or address.is_unspecified or
            address.is_reserved):
        raise ValueError("يسمح فقط بنطاق IPv4 خاص صالح داخل الشبكة المحلية، دون loopback أو link-local.")
    if network.prefixlen < 21:
        raise ValueError("للحماية، الحد الأقصى للفحص هو شبكة /21 واحدة (2046 عنواناً).")
    return network

def validate_monitor_targets(values) -> list[str]:
    if not isinstance(values, list) or not values or len(values) > 100:
        raise ValueError("أرسل قائمة من 1 إلى 100 عنوان IP.")
    targets = []
    for value in values:
        ip = ipaddress.ip_address(str(value))
        if (ip.version != 4 or not ip.is_private or ip.is_multicast or ip.is_loopback or
                ip.is_link_local or ip.is_unspecified or ip.is_reserved):
            raise ValueError("تحديث الحالة يسمح فقط بعناوين IPv4 الخاصة للأجهزة المسجلة.")
        targets.append(str(ip))
    return list(dict.fromkeys(targets))

def monitor_targets(values) -> list[dict]:
    targets = validate_monitor_targets(values)
    def check(ip):
        started = time.monotonic()
        online = ping(ip)
        return {"ip": ip, "status": "متصل" if online else "غير متصل",
                "reachable": online, "checked_at": int(time.time()),
                "latency_ms": round((time.monotonic() - started) * 1000) if online else None,
                "method": "ICMP"}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(20, len(targets))) as pool:
        return list(pool.map(check, targets))


def ping_detailed(ip_value: str, count: int = 4) -> dict:
    targets = validate_monitor_targets([ip_value])
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 10:
        raise ValueError("عدد محاولات Ping يجب أن يكون من 1 إلى 10.")
    ip = targets[0]
    samples = []
    for _ in range(count):
        started = time.monotonic()
        ok = ping(ip)
        elapsed = round((time.monotonic() - started) * 1000, 2)
        if ok:
            samples.append(elapsed)
    loss = round((count - len(samples)) * 100 / count, 1)
    return {"ip": ip, "sent": count, "received": len(samples), "lost": count-len(samples),
            "packet_loss_percent": loss, "min_ms": min(samples) if samples else None,
            "avg_ms": round(sum(samples)/len(samples), 2) if samples else None,
            "max_ms": max(samples) if samples else None,
            "status": "يستجيب" if samples else "لم يرد على ICMP",
            "note": "عدم الرد لا يثبت توقف الجهاز؛ قد يكون ICMP محجوباً."}


def run_speedtest() -> dict:
    base = "https://speed.cloudflare.com"
    download_bytes, upload_bytes = 5 * 1024 * 1024, 1 * 1024 * 1024
    def transfer(url, data=None):
        req = urllib.request.Request(url, data=data,
            headers={"User-Agent": "NETSORA-AI-SpeedTest/1.0",
                     "Content-Type": "application/octet-stream"},
            method="POST" if data is not None else "GET")
        started = time.monotonic()
        with urllib.request.urlopen(req, timeout=20) as response:
            total = 0
            while True:
                chunk = response.read(65536)
                if not chunk: break
                total += len(chunk)
                if total > 6 * 1024 * 1024:
                    raise ValueError("Speed test response exceeded its safety limit.")
        return total, max(time.monotonic() - started, 0.001)
    started = time.monotonic()
    req = urllib.request.Request(base + "/cdn-cgi/trace",
                                 headers={"User-Agent": "NETSORA-AI-SpeedTest/1.0"})
    with urllib.request.urlopen(req, timeout=10) as response: response.read(4096)
    latency = round((time.monotonic() - started) * 1000, 2)
    down, down_time = transfer(base + "/__down?bytes=" + str(download_bytes))
    _, up_time = transfer(base + "/__up", b"0" * upload_bytes)
    return {"download_mbps": round(down * 8 / down_time / 1_000_000, 2),
            "upload_mbps": round(upload_bytes * 8 / up_time / 1_000_000, 2),
            "latency_ms": latency, "download_bytes": down, "upload_bytes": upload_bytes,
            "server": "Cloudflare speed.cloudflare.com",
            "note": "قياس تقريبي من الجهاز الذي يشغّل NETSORA Agent؛ قد تختلف النتيجة عن جهاز آخر."}


def detect_attendance_devices(values) -> list[dict]:
    targets = validate_monitor_targets(values)
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(16, len(targets))) as pool:
        observations = list(pool.map(probe, targets))
    found = []
    for row in observations:
        label, confidence, evidence = classify(row.get("open_ports", []), row.get("hostname", ""))
        if "بصمة" in label or "حضور" in label:
            vendor_hint = vendor_from_mac(row.get("mac", "")) if row.get("mac") else "غير معروف"
            found.append({"ip": row["ip"], "hostname": row.get("hostname", ""),
                "mac": row.get("mac", ""), "vendor_hint": vendor_hint,
                "device_type": label, "model": None, "confidence": confidence,
                "evidence": [evidence] + (["المنفذ TCP/4370 مفتوح"] if 4370 in row.get("open_ports", []) else []),
                "open_ports": row.get("open_ports", []),
                "identification_limit": "لا يمكن تأكيد الشركة والطراز من رقم المنفذ وحده؛ يلزم SNMP أو بروتوكول/API خاص بالجهاز."})
    return found


def discover(cidr: str) -> list[dict]:
    network = validate_network(cidr)
    hosts = [str(x) for x in network.hosts()]
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(128, len(hosts))) as pool:
        alive = [ip for ip, ok in zip(hosts, pool.map(ping, hosts)) if ok]
    # ARP cache may contain hosts that do not answer ICMP.
    macs = arp_table()
    alive = sorted(set(alive) | (set(macs) & set(hosts)), key=lambda x: tuple(map(int, x.split("."))))
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
        results = list(pool.map(probe, alive))
    for item in results:
        item["mac"] = macs.get(item["ip"], "")
        item["vendor"] = vendor_from_mac(item["mac"]) if item["mac"] else "MAC غير متاح"
        item["type"], item["confidence"], evidence = classify(item["open_ports"], item["hostname"])
        item["evidence"] = [evidence]
        if item["vendor"] != "غير معروف من MAC" and item["mac"]:
            item["evidence"].append("مطابقة بادئة MAC (OUI)")
    # ONVIF and SSDP discovery supplements IP/TCP scans where multicast is allowed.
    try:
        multicast = discover_multicast(timeout=0.8)
    except Exception:
        multicast = {}
    by_ip = {row["ip"]: row for row in results}
    for ip, observations in multicast.items():
        target = by_ip.get(ip)
        if target is None:
            target = {"ip": ip, "hostname": "", "mac": macs.get(ip, ""),
                      "open_ports": [], "type": "جهاز مكتشف عبر multicast",
                      "vendor": vendor_from_mac(macs[ip]) if ip in macs else "غير معروف",
                      "confidence": 0.0, "evidence": []}
            results.append(target)
            by_ip[ip] = target
        for observation in observations:
            target["evidence"].extend(x for x in observation.get("evidence", [])
                                      if x not in target["evidence"])
            if observation.get("model") and not target.get("model"):
                target["model"] = observation["model"]
            if observation.get("management_url"):
                target.setdefault("management_urls", []).append(observation["management_url"])
            if observation.get("hostname") and not target.get("hostname"):
                target["hostname"] = observation["hostname"]
            if observation.get("confidence", 0) > target.get("confidence", 0):
                target["confidence"] = observation["confidence"]
                target["type"] = observation.get("device_type", target["type"])
    return results

def unifi_observations(inventory: dict) -> dict[str, list[dict]]:
    """Translate UniFi infrastructure and active clients to registry observations."""
    devices = [{
        "ip": row.get("ip", ""), "mac": row.get("mac", ""),
        "hostname": row.get("name", ""), "vendor": "Ubiquiti",
        "model": row.get("model", ""), "platform": "UniFi",
        "version": row.get("version", ""), "type": row.get("type", "UniFi network device"),
        "status": row.get("state", ""), "confidence": 1.0,
        "evidence": ["UniFi Network API inventory"]
    } for row in inventory.get("devices", []) if isinstance(row, dict)]
    clients = [{
        "ip": row.get("ip", ""), "mac": row.get("mac", ""),
        "hostname": row.get("hostname") or row.get("name", ""),
        "vendor": "", "model": "", "platform": "UniFi client",
        "type": "عميل سلكي" if row.get("is_wired") else "عميل Wi-Fi",
        "status": "متصل", "confidence": 0.95,
        "evidence": ["UniFi client session"]
    } for row in inventory.get("clients", []) if isinstance(row, dict)]
    return {"unifi_devices": devices, "unifi_clients": clients}


def capabilities_payload() -> dict:
    """Advertise only capabilities that are implemented in this local Agent."""
    return {
        "discovery": ["icmp", "arp", "reverse_dns", "tcp_fingerprint",
                       "onvif_ws_discovery", "ssdp", "snmpv3_identity", "snmpv2c_identity", "detailed_icmp_ping", "cloudflare_speedtest", "attendance_fingerprint"],
        "adapter_framework": {
            "registry": "adapter_framework.py",
            "mode": "read_only",
            "credential_storage": "none",
            "deployment_profiles": {"supported": True, "validation_endpoint": "POST /profiles/validate", "persistent_storage": False},
            "adapters": DEFAULT_REGISTRY.list(),
            "implemented_connectors": [row["id"] for row in DEFAULT_REGISTRY.list(implemented_only=True)],
            "note": "Vendor capability profiles are not proprietary API integrations. Only adapters marked implemented are executable."
        },
        "vendor_fingerprints": {
            "registry": "vendor_registry.py",
            "camera_vendors": ["Hikvision", "Dahua", "Axis", "Uniview", "Hanwha Vision",
                               "Bosch", "Vivotek", "Reolink", "Avigilon", "Pelco",
                               "Tiandy", "TVT", "Milesight"],
            "wifi_network_vendors": ["Ubiquiti", "Cisco", "Cisco Meraki", "Aruba", "HPE",
                                     "TP-Link", "Ruijie", "Ruckus", "Cambium", "Huawei",
                                     "H3C", "Extreme Networks", "Netgear", "D-Link",
                                     "Zyxel", "Grandstream", "MikroTik"],
            "server_storage_vendors": ["Dell", "HPE", "Lenovo", "Supermicro", "Fujitsu",
                                       "IBM", "VMware", "Microsoft", "Proxmox", "Nutanix",
                                       "Synology", "QNAP", "TrueNAS", "NetApp", "Dell EMC"],
            "note": "Vendor/model identification is best-effort. Exact model requires explicit device evidence."
        },
        "snmp": {"available": importlib.util.find_spec("pysnmp") is not None, "status": "installed" if importlib.util.find_spec("pysnmp") is not None else "optional_dependency_missing", "version": "v3",
            "security": "authPriv", "mode": "read_only",
            "note": "Requires optional pysnmp>=7,<8; UDP/161; private IPv4 target only."},
        "unifi_api": {"available": True, "platforms": ["UniFi OS", "UDM", "UDM Pro"],
            "transport": "verified HTTPS", "mode": "read_only", "credential_storage": "none"},
        "routeros_api_ssl": {"available": True, "versions": ["6.49", "7"],
            "mode": "read_only", "transport": "TLS/API-SSL", "credential_storage": "none"},
        "remote_access": {"enabled": False, "status": "not_configured",
            "reason": "No authenticated pairing, remote connector or cloud relay is implemented."},
        "device_management": False,
        "limits": {"max_single_scan_prefix": 21, "max_single_scan_hosts": 2046,
            "max_discovery_scope_addresses": 1000000, "max_discovery_scope_networks": 256,
            "max_parallel_discovery_jobs": 2, "max_monitor_targets_per_request": 100,
            "max_inventory_sources": 12,
            "max_rows_per_source": 2048},
        "security": {"bind_address": "127.0.0.1", "remote_access": False,
            "vendor_adapters": "read_only", "credential_storage": "none"}
    }

def validate_agent_host(host: str) -> bool:
    """Reject unexpected Host headers to reduce DNS-rebinding exposure."""
    return (host or "").lower() in ALLOWED_HOSTS

def validate_agent_origin(origin: str) -> bool:
    """Allow state-changing/local inventory requests only from known UI origins."""
    return (origin or "") in ALLOWED_ORIGINS

class Handler(BaseHTTPRequestHandler):
    def host_allowed(self) -> bool:
        if validate_agent_host(self.headers.get("Host", "")):
            return True
        self.send_json(403, {"error": "Agent accepts requests only through localhost."})
        return False

    def send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        self.wfile.write(body)
    def do_OPTIONS(self):
        if not self.host_allowed(): return
        origin = self.headers.get("Origin", "")
        if origin not in ALLOWED_ORIGINS:
            return self.send_json(403, {"error": "Origin not allowed"})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
    def do_GET(self):
        if not self.host_allowed(): return
        if self.path == "/health":
            return self.send_json(200, {"name": "NETSORA Local Agent", "version": VERSION,
                "status": "ready", "uptime_seconds": max(0, int(time.monotonic() - AGENT_STARTED_AT))})
        if self.path == "/capabilities":
            return self.send_json(200, capabilities_payload())
        if self.path == "/management/actions":
            return self.send_json(200, {"actions": management_catalog(), "approval_required": True})
        if self.path == "/local-networks":
            networks = detect_local_networks()
            return self.send_json(200, {"networks": networks, "count": len(networks), "auto_scan_available": len(networks) == 1})
        if urlsplit(self.path).path.startswith("/discover/jobs/"):
            job_id = urlsplit(self.path).path.rsplit("/", 1)[-1]
            query = parse_qs(urlsplit(self.path).query)
            try:
                offset = int(query.get("offset", ["0"])[0])
                limit = int(query.get("limit", ["500"])[0])
                job = get_discovery_job(job_id, offset=offset, limit=limit)
            except (TypeError, ValueError):
                return self.send_json(400, {"error": "Invalid discovery result page."})
            return self.send_json(200, job) if job else self.send_json(404, {"error": "Discovery job not found."})
        self.send_json(404, {"error": "Not found"})
    def do_POST(self):
        if not self.host_allowed(): return
        origin = self.headers.get("Origin", "")
        if not validate_agent_origin(origin):
            return self.send_json(403, {"error": "A trusted NETSORA UI Origin is required."})
        if self.path not in ("/discover", "/discover/start", "/discover/cancel", "/monitor", "/ping", "/speedtest", "/attendance/detect", "/routeros/inventory", "/unifi/inventory", "/snmpv3/inventory", "/snmpv2c/inventory", "/inventory/merge", "/profiles/validate", "/credentials/save", "/credentials/load", "/credentials/delete", "/management/propose", "/management/execute", "/ai/diagnose", "/ai/anomalies"):
            return self.send_json(404, {"error": "Not found"})
        try:
            raw_size = self.headers.get("Content-Length")
            if raw_size is None:
                return self.send_json(411, {"error": "Content-Length is required."})
            size = int(raw_size)
            limit = 1048576 if self.path in ("/inventory/merge", "/ai/diagnose", "/ai/anomalies") else 8192
            if size < 0:
                return self.send_json(400, {"error": "Invalid Content-Length."})
            if size > limit:
                return self.send_json(413, {"error": "Request too large."})
            raw_body = self.rfile.read(size)
            if len(raw_body) != size:
                return self.send_json(400, {"error": "Incomplete request body."})
            data = json.loads(raw_body or b"{}")
            if not isinstance(data, dict):
                return self.send_json(400, {"error": "JSON request body must be an object."})
            if self.path == "/ai/anomalies":
                result = ai_detect_anomalies(data.get("history", []), data.get("min_samples", 5))
                return self.send_json(200, result)
            if self.path == "/ai/diagnose":
                result = ai_diagnose(data)
                return self.send_json(200, result)
            if self.path == "/management/propose":
                try:
                    proposal = propose_routeros_action(
                        str(data.get("host", "")), str(data.get("username", "")),
                        str(data.get("password", "")), str(data.get("action", "")),
                        data.get("params", {}))
                    return self.send_json(200, proposal)
                except ValueError:
                    raise
                except Exception:
                    return self.send_json(502, {"error": "تعذر إعداد المعاينة. تحقق من اتصال API-SSL وصلاحية قراءة هوية الراوتر والواجهات."})
            if self.path == "/management/execute":
                try:
                    result = execute_approved_action(
                        str(data.get("proposal_id", "")), str(data.get("host", "")),
                        str(data.get("username", "")), str(data.get("password", "")))
                    return self.send_json(200, result)
                except ValueError:
                    raise
                except Exception:
                    return self.send_json(502, {"error": "تعذر التنفيذ أو التحقق من النتيجة. تحقق من صلاحية الكتابة واتصال الراوتر، وافحص القيمة الحالية يدوياً قبل إعادة المحاولة؛ الموافقة الحالية استُهلكت."})
            if self.path in ("/credentials/save", "/credentials/load", "/credentials/delete"):
                if self.path == "/credentials/save":
                    record_id = data.get("id")
                    credential = data.get("credential")
                    get_credential_vault().save(record_id, credential)
                    return self.send_json(200, {"saved": True, "encrypted_at_rest": True,
                        "protection": "Windows DPAPI CurrentUser"})
                if self.path == "/credentials/load":
                    credential = get_credential_vault().load(data.get("id"))
                    if credential is None:
                        return self.send_json(404, {"error": "No saved credential exists for this device."})
                    return self.send_json(200, {"credential": credential,
                        "encrypted_at_rest": True, "protection": "Windows DPAPI CurrentUser"})
                deleted = get_credential_vault().delete(data.get("id"))
                return self.send_json(200, {"deleted": deleted})
            if self.path == "/profiles/validate":
                profile = validate_profile(data.get("profile", {}))
                return self.send_json(200, {"profile": profile,
                    "validated": True, "persistent_storage": False,
                    "note": "Profile configuration is validated in memory only; credentials are not accepted or stored."})
            if self.path == "/inventory/merge":
                sources = data.get("sources")
                if not isinstance(sources, dict) or len(sources) > 12:
                    return self.send_json(400, {"error": "Provide a sources object with at most 12 adapters."})
                if any(not isinstance(rows, list) or len(rows) > 2048 for rows in sources.values()):
                    return self.send_json(400, {"error": "Each source must contain at most 2048 device records."})
                devices = merge_observations(sources)
                return self.send_json(200, {"devices": devices, "count": len(devices),
                    "source_count": len(sources), "deduplication": "MAC then private IPv4",
                    "read_only": True, "timestamp": int(time.time())})
            if self.path == "/discover/start":
                job = start_discovery_job(data.get("cidrs"), discover)
                return self.send_json(202, job)
            if self.path == "/discover/cancel":
                job = cancel_discovery_job(str(data.get("job_id", "")))
                return self.send_json(200, job) if job else self.send_json(404, {"error": "Discovery job not found."})
            if self.path == "/monitor":
                results = monitor_targets(data.get("ips"))
                return self.send_json(200, {"devices": results, "count": len(results), "timestamp": int(time.time())})
            if self.path == "/ping":
                result = ping_detailed(str(data.get("ip", "")), data.get("count", 4))
                return self.send_json(200, result)
            if self.path == "/speedtest":
                return self.send_json(200, run_speedtest())
            if self.path == "/attendance/detect":
                results = detect_attendance_devices(data.get("ips"))
                return self.send_json(200, {"devices": results, "count": len(results),
                    "identified_exact_models": 0, "read_only": True,
                    "note": "نتائج مرشحة مبنية على أدلة الشبكة؛ لا يُفترض موديل غير معلن من الجهاز."})
            if self.path == "/routeros/inventory":
                host = validate_router_host(str(data.get("host", "")))
                username = str(data.get("username", ""))
                password = str(data.get("password", ""))
                port = validate_router_port(data.get("port", 8729))
                if not username or not password:
                    return self.send_json(400, {"error": "RouterOS username and password are required."})
                inventory = RouterOSClient(host, username, password, port=port, timeout=5.0).inventory()
                # Expose a canonical device list alongside the detailed snapshot.
                router_rows = list(inventory.get("devices", []))
                identity = (inventory.get("identity") or [{}])[0]
                resource = (inventory.get("resource") or [{}])[0]
                router_rows.append({
                    "ip": host, "hostname": identity.get("name", ""),
                    "vendor": "MikroTik", "model": resource.get("board-name", ""),
                    "platform": "RouterOS", "version": resource.get("version", ""),
                    "device_type": "راوتر MikroTik", "source": "RouterOS identity",
                    "confidence": 1.0,
                    "evidence": ["هوية الراوتر جُمعت عبر RouterOS API-SSL"]
                })
                canonical = merge_observations({"routeros": router_rows})
                # RouterOS interface byte counters are cumulative snapshots.
                # They are not Mbps until two timestamped samples are compared.
                traffic_interfaces = []
                for row in inventory.get("interfaces", []):
                    rx = row.get("rx-byte")
                    tx = row.get("tx-byte")
                    if rx is None and tx is None:
                        continue
                    try:
                        rx_bytes = max(0, int(rx or 0))
                        tx_bytes = max(0, int(tx or 0))
                    except (TypeError, ValueError):
                        continue
                    traffic_interfaces.append({
                        "name": row.get("name", ""),
                        "type": row.get("type", ""),
                        "running": row.get("running", ""),
                        "disabled": row.get("disabled", ""),
                        "mac_address": row.get("mac-address", ""),
                        "mtu": row.get("mtu", ""),
                        "actual_mtu": row.get("actual-mtu", ""),
                        "comment": row.get("comment", ""),
                        "rx_bytes": rx_bytes,
                        "tx_bytes": tx_bytes,
                    })
                # Build a compact, factual port inventory from RouterOS interface
                # and bridge-port tables. Missing values remain empty; no speed
                # or VLAN is inferred when RouterOS did not return it.
                bridge_port_rows = inventory.get("bridge_ports", [])
                bridge_hosts = inventory.get("bridge_hosts", [])
                port_inventory = []
                for row in inventory.get("interfaces", []):
                    name = row.get("name", "")
                    configured = [p for p in bridge_port_rows
                                  if p.get("interface", "") == name]
                    learned = [h for h in bridge_hosts
                               if h.get("on-interface", "") == name]
                    port_inventory.append({
                        "name": name,
                        "type": row.get("type", ""),
                        "running": row.get("running", ""),
                        "disabled": row.get("disabled", ""),
                        "mac_address": row.get("mac-address", ""),
                        "mtu": row.get("mtu", ""),
                        "actual_mtu": row.get("actual-mtu", ""),
                        "comment": row.get("comment", ""),
                        "bridge": configured[0].get("bridge", "") if configured else "",
                        "pvid": configured[0].get("pvid", "") if configured else "",
                        "hw_offload": configured[0].get("hw", "") if configured else "",
                        "learned_mac_count": len(learned),
                        "rx_bytes": next((x["rx_bytes"] for x in traffic_interfaces
                                          if x["name"] == name), None),
                        "tx_bytes": next((x["tx_bytes"] for x in traffic_interfaces
                                          if x["name"] == name), None),
                    })
                return self.send_json(200, {"router": inventory, "devices": router_rows,
                    "canonical_devices": canonical, "device_count": len(canonical),
                    "port_inventory": port_inventory,
                    "port_count": len(port_inventory),
                    "traffic": {"source": "RouterOS interface counters",
                        "unit": "bytes", "sampled_at": int(time.time()),
                        "rate_available": False,
                        "note": "Mbps requires comparison of at least two timestamped counter samples.",
                        "interfaces": traffic_interfaces},
                    "host": host, "transport": "API-SSL", "read_only": True,
                    "credential_storage": "none"})
            if self.path == "/unifi/inventory":
                host = validate_controller_host(str(data.get("host", "")))
                username, password = str(data.get("username", "")), str(data.get("password", ""))
                site = str(data.get("site", "default"))
                if not username or not password:
                    return self.send_json(400, {"error": "UniFi username and password are required."})
                inventory = UniFiClient(host, username, password, site=site, timeout=8.0).inventory()
                # Convert UniFi infrastructure and client observations into the
                # same source-aware registry used by RouterOS, SNMPv3 and LAN scans.
                observations = unifi_observations(inventory)
                unifi_devices = observations["unifi_devices"]
                unifi_clients = observations["unifi_clients"]
                canonical = merge_observations(observations)
                return self.send_json(200, {"inventory": inventory,
                    "devices": unifi_devices, "clients": unifi_clients,
                    "canonical_devices": canonical, "device_count": len(canonical),
                    "read_only": True, "transport": "verified HTTPS",
                    "credential_storage": "none"})
            if self.path == "/snmpv2c/inventory":
                host = validate_snmp_target(str(data.get("host", "")), data.get("port", 161))
                community = str(data.get("community", ""))
                if not community:
                    return self.send_json(400, {"error": "A read-only SNMP community is required."})
                inventory = SNMPv2cClient(host, community, port=data.get("port", 161)).inventory()
                ident = inventory.get("identity", {})
                classified = inventory.get("classification", {})
                snmp_rows = [{
                    "ip": host, "hostname": ident.get("sysName", ""),
                    "vendor": classified.get("vendor", ""),
                    "model": classified.get("model", ""),
                    "platform": ident.get("sysDescr", ""),
                    "device_type": classified.get("device_type", "جهاز SNMP غير محدد"),
                    "source": "SNMPv2c", "confidence": classified.get("confidence", 0.0),
                    "evidence": classified.get("evidence") or ["SNMPv2c identity"]
                }]
                canonical = merge_observations({"snmpv2c": snmp_rows})
                return self.send_json(200, {"inventory": inventory, "devices": snmp_rows,
                    "canonical_devices": canonical, "device_count": len(canonical),
                    "read_only": True, "transport": "SNMPv2c community",
                    "credential_storage": "none"})
            if self.path == "/snmpv3/inventory":
                host = validate_snmp_target(str(data.get("host", "")), data.get("port", 161))
                username = str(data.get("username", ""))
                auth_key, priv_key = str(data.get("auth_key", "")), str(data.get("priv_key", ""))
                if not username or not auth_key or not priv_key:
                    return self.send_json(400, {"error": "SNMPv3 username, auth_key and priv_key are required."})
                inventory = SNMPv3Client(host, username, auth_key, priv_key,
                    auth_protocol=str(data.get("auth_protocol", "SHA")),
                    priv_protocol=str(data.get("priv_protocol", "AES")),
                    port=data.get("port", 161)).inventory()
                ident = inventory.get("identity", {})
                from snmpv3 import classify_snmp_identity
                classified = classify_snmp_identity(ident)
                snmp_rows = [{
                    "ip": host, "hostname": ident.get("sysName", ""),
                    "vendor": classified["vendor"],
                    "model": classified["model"],
                    "platform": ident.get("sysDescr", ""),
                    "device_type": classified["device_type"], "source": "SNMPv3",
                    "confidence": classified["confidence"],
                    "evidence": classified["evidence"] or ["SNMPv3 identity"]
                }]
                canonical = merge_observations({"snmpv3": snmp_rows})
                return self.send_json(200, {"inventory": inventory, "devices": snmp_rows,
                    "canonical_devices": canonical, "device_count": len(canonical),
                    "read_only": True, "transport": "SNMPv3 authPriv",
                    "credential_storage": "none"})
            if data.get("profile") == "snmp":
                return self.send_json(501, {"error": "SNMP adapter is not available in this profile. Use the dedicated SNMPv3 or SNMPv2c inventory endpoint; no SNMP credentials were used."})
            cidr = str(data.get("cidr", "")).strip() or auto_detect_network()
            results = discover(cidr)
            return self.send_json(200, {"devices": results, "count": len(results), "timestamp": int(time.time())})
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            return self.send_json(400, {"error": str(exc) or "Invalid request body."})
        except Exception:
            return self.send_json(502, {"error": "Device connection/discovery failed. Verify the device API, trusted certificate or SNMP settings, credentials and LAN reachability."})
    def log_message(self, *_):
        pass

if __name__ == "__main__":
    print(f"NETSORA Local Agent {VERSION} listening on http://127.0.0.1:8765")
    print("Loopback only. Scan only private networks you are authorized to administer.")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()

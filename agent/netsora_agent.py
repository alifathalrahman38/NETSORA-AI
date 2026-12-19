#!/usr/bin/env python3
"""NETSORA AI local discovery agent — safe, vendor-neutral LAN inventory MVP.
Python 3.10+, standard library only. Binds to loopback; scans at most one /24.
"""
from __future__ import annotations
import concurrent.futures, ipaddress, json, platform, re, socket, subprocess, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "0.1.0"
ALLOWED_ORIGINS = {"https://alifathalrahman38.github.io", "http://localhost:8000", "http://127.0.0.1:8000"}
PORTS = (22, 23, 53, 80, 443, 445, 554, 3389, 5000, 5001, 8000, 8080, 8443, 8291, 8728, 8729, 9100)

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
    kind = "جهاز شبكة / غير محدد"
    if 8291 in opened or 8728 in opened or 8729 in opened: kind = "راوتر / MikroTik محتمل"
    elif 554 in opened: kind = "كاميرا IP أو NVR محتمل"
    elif 3389 in opened or 445 in opened: kind = "كمبيوتر أو سيرفر محتمل"
    elif 9100 in opened: kind = "طابعة محتملة"
    elif 5000 in opened or 5001 in opened: kind = "NAS / سيرفر محتمل"
    elif 22 in opened and (80 in opened or 443 in opened): kind = "راوتر / سويتش / سيرفر مُدار"
    elif 80 in opened or 443 in opened: kind = "واجهة إدارة ويب — نوع الجهاز غير مؤكد"
    return {"ip": ip, "hostname": hostname, "mac": "", "open_ports": opened, "type": kind, "vendor": "يحتاج SNMP/API أو قاعدة OUI"}

def discover(cidr: str) -> list[dict]:
    network = ipaddress.ip_network(cidr, strict=False)
    if not network.is_private or network.version != 4:
        raise ValueError("يسمح فقط بنطاق IPv4 خاص داخل الشبكة المحلية.")
    if network.prefixlen < 24:
        raise ValueError("للحماية، الحد الأقصى للفحص هو شبكة /24 واحدة.")
    hosts = [str(x) for x in network.hosts()]
    if len(hosts) > 254:
        raise ValueError("نطاق الفحص أكبر من الحد المسموح.")
    with concurrent.futures.ThreadPoolExecutor(max_workers=48) as pool:
        alive = [ip for ip, ok in zip(hosts, pool.map(ping, hosts)) if ok]
    # ARP cache may contain hosts that do not answer ICMP.
    macs = arp_table()
    alive = sorted(set(alive) | (set(macs) & set(hosts)), key=lambda x: tuple(map(int, x.split("."))))
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
        results = list(pool.map(probe, alive))
    for item in results:
        item["mac"] = macs.get(item["ip"], "")
    return results

class Handler(BaseHTTPRequestHandler):
    def send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "https://alifathalrahman38.github.io")
        self.send_header("Vary", "Origin")
        self.end_headers()
        self.wfile.write(body)
    def do_OPTIONS(self):
        origin = self.headers.get("Origin", "")
        if origin not in ALLOWED_ORIGINS:
            return self.send_json(403, {"error": "Origin not allowed"})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
    def do_GET(self):
        if self.path == "/health":
            return self.send_json(200, {"name": "NETSORA Local Agent", "version": VERSION, "status": "ready"})
        self.send_json(404, {"error": "Not found"})
    def do_POST(self):
        origin = self.headers.get("Origin", "")
        if origin and origin not in ALLOWED_ORIGINS:
            return self.send_json(403, {"error": "Origin not allowed"})
        if self.path != "/discover":
            return self.send_json(404, {"error": "Not found"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 2048: return self.send_json(413, {"error": "Request too large"})
            data = json.loads(self.rfile.read(size) or b"{}")
            results = discover(str(data.get("cidr", "")))
            return self.send_json(200, {"devices": results, "count": len(results), "timestamp": int(time.time())})
        except (ValueError, json.JSONDecodeError) as exc:
            return self.send_json(400, {"error": str(exc)})
        except Exception:
            return self.send_json(500, {"error": "Discovery failed; check local agent logs."})
    def log_message(self, *_):
        pass

if __name__ == "__main__":
    print(f"NETSORA Local Agent {VERSION} listening on http://127.0.0.1:8765")
    print("Loopback only. Scan only private networks you are authorized to administer.")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()

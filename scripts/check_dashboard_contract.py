#!/usr/bin/env python3
"""Static contract checks for high-risk dashboard interactions."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "index.html").read_text(encoding="utf-8")
agent = (ROOT / "agent/netsora_agent.py").read_text(encoding="utf-8")

required_ids = [
    "assetSearch", "assetStatusFilter", "assetTypeFilter", "assetSortFilter",
    "assetResetFilters", "assetList", "inventorySummary", "mapInspector",
    "exportBtn", "exportCsvBtn", "importAssetsBtn", "importAssetsFile",
    "refreshStatuses", "startDiscovery", "connectRouter", "connectUnifi",
    "scanSnmp", "runCheck",
]
missing = [name for name in required_ids if not re.search(
    rf"""id=["']{re.escape(name)}["']""", html)]
if missing:
    raise SystemExit("Missing dashboard controls: " + ", ".join(missing))

checks = {
    "JSON import file-size limit": "file.size>10*1024*1024" in html,
    "JSON import record limit": "rows.length>20000" in html,
    "JSON import confirmation": "سيتم دمجها مع السجل الحالي دون حذف" in html,
    "JSON backup identity validation": "parsed.app!=='NETSORA AI'" in html,
    "JSON import field allowlist": "const allowed=new Set(" in html,
    "JSON backup version metadata": "createdAt:new Date().toISOString()" in html,
    "CSV formula neutralization": "value.trimStart()" in html and "if(/^[=+@-]/.test(value.trimStart()))" in html,
    "device identity conflict warning": "identityWarning" in html,
    "identity conflict filter": '<option value="conflicts">' in html,
    "attendance device filter": '<option value="access">' in html,
    "printer device filter": '<option value="printer">' in html,
    "source row bound": ".slice(0,5000)" in html,
    "inventory pagination": "INVENTORY_PAGE_SIZE=50" in html and "pageRows=a.slice(" in html,
    "topology progressive expansion": "MAP_GROUP_PAGE_SIZE=12" in html and "mapGroupVisible[key]=visible+MAP_GROUP_PAGE_SIZE" in html,
    "topology expansion controls": "topology-load-more" in html and "عرض المزيد" in html,

    "observed topology renderer": "function renderObservedSegments(map,assets)" in html and "renderObservedSegments(map,assets)" in html,
    "LLDP/MNDP neighbor identity mapping": "neighborIdentity:item.neighbor_identity" in html and "neighborIdentity:d.neighbor_identity" in html,
    "observed neighbor relationship display": "جيران LLDP / MNDP المرصودون" in html and "neighborPlatform:item.neighbor_platform" in html,
    "bridge and VLAN evidence grouping": "bridgePortBridge:item.bridge_port_bridge" in html and "x.vlan?'VLAN '+x.vlan" in html,
    "topology avoids invented physical links": "لا تمثل هذه البيانات بالضرورة كل الوصلات الفيزيائية" in html,
    "large inventory monitoring batches": "slice(0,2046)" in html and "const batchSize=100" in html and "offset+=batchSize" in html,
    "monitoring progress feedback": "تحديث المراقبة:" in html and "اكتمل جزئياً." in html,
    "first monitoring baseline history": "بدأت المراقبة — الجهاز يستجيب" in html,
    "monitoring state transition history": "عاد الجهاز للاستجابة" in html and "توقف الرد على Ping" in html,
    "pager navigation": "inventory-pager" in html and "inventoryPage++" in html,
    "source cache failure handled": "source cache could not be persisted" in html,
    "PWA service worker registration": "navigator.serviceWorker.register('./sw.js')" in html,
    "agent loopback-only bind": "127.0.0.1" in agent,
    "agent remote access disabled": '"remote_access": {"enabled": False' in agent,
}
failed = [label for label, passed in checks.items() if not passed]
if failed:
    raise SystemExit("Dashboard contract failed: " + ", ".join(failed))
print(f"Dashboard contract passed: {len(required_ids)} controls and {len(checks)} safety/feature checks.")

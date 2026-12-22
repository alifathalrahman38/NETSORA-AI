"""Extensible, evidence-based vendor and device-family fingerprints.

This registry intentionally identifies vendors/families, not exact models from
MAC prefixes or opaque enterprise OIDs. Add model/firmware-specific adapters as
separate modules when a vendor API is available and authorized.
"""
from __future__ import annotations

VENDOR_FINGERPRINTS = {
    "MikroTik": ("mikrotik", "routeros"),
    "Ubiquiti": ("ubiquiti", "unifi", "edgeos"),
    "Cisco": ("cisco", "catalyst", "ios xe", "nx-os"),
    "Cisco Meraki": ("meraki",),
    "Huawei": ("huawei", "vrp"),
    "H3C": ("h3c", "comware"),
    "HPE": ("hewlett packard enterprise", "hewlett packard", "procurve", "arubaos-switch", "proliant"),
    "Aruba": ("aruba", "arubaos"),
    "Juniper": ("juniper", "junos"),
    "Fortinet": ("fortinet", "fortigate", "fortios"),
    "Palo Alto Networks": ("palo alto", "pan-os"),
    "Check Point": ("check point", "gaia"),
    "SonicWall": ("sonicwall",),
    "Sophos": ("sophos",),
    "WatchGuard": ("watchguard",),
    "TP-Link": ("tp-link", "tplink", "omada"),
    "Ruijie": ("ruijie", "rey ee"),
    "Ruckus": ("ruckus", "smartzone", "unleashed"),
    "Cambium": ("cambium", "cnmaestro"),
    "Extreme Networks": ("extreme networks", "extremexos"),
    "Netgear": ("netgear",),
    "D-Link": ("d-link", "dlink"),
    "Zyxel": ("zyxel",),
    "Grandstream": ("grandstream",),
    "Allied Telesis": ("allied telesis",),
    "Dell": ("dell", "powerconnect", "os10"),

    "Lenovo": ("lenovo", "thinksystem"),
    "Supermicro": ("supermicro",),
    "Fujitsu": ("fujitsu",),
    "IBM": ("ibm",),
    "Cisco UCS": ("ucs",),
    "VMware": ("vmware", "esxi", "vcenter"),
    "Microsoft": ("microsoft", "windows server", "hyper-v"),
    "Proxmox": ("proxmox",),
    "Nutanix": ("nutanix",),
    "Synology": ("synology", "diskstation"),
    "QNAP": ("qnap",),
    "TrueNAS": ("truenas", "freenas"),
    "NetApp": ("netapp",),
    "Dell EMC": ("dell emc", "isilon", "powerstore"),
    "Hikvision": ("hikvision",),
    "Dahua": ("dahua", "imou"),
    "Axis": ("axis communications", "axis network camera"),
    "Uniview": ("uniview", "unv"),
    "Hanwha Vision": ("hanwha", "wisenet"),
    "Bosch": ("bosch security", "bosch video"),
    "Vivotek": ("vivotek",),
    "Reolink": ("reolink",),
    "Avigilon": ("avigilon",),
    "Pelco": ("pelco",),
    "Tiandy": ("tiandy",),
    "TVT": ("tvt",),
    "Milesight": ("milesight",),
    "ZKTeco": ("zkteco", "zkaccess"),
    "Anviz": ("anviz",),
    "Suprema": ("suprema",),
    "HikCentral": ("hikcentral",),
    "Milestone": ("milestone", "xprotect"),
    "Genetec": ("genetec", "security center"),
    "Nx Witness": ("network optix", "nx witness"),
    "Blue Iris": ("blue iris",),
    "VMS": ("video management system",),
    "HP": ("hewlett-packard",),
    "Epson": ("epson",),
    "Brother": ("brother",),
    "Canon": ("canon",),
    "Kyocera": ("kyocera",),
    "Ricoh": ("ricoh",),
    "Xerox": ("xerox",),
    "Lexmark": ("lexmark",),
    "APC": ("american power conversion", "apc ups"),
    "Eaton": ("eaton",),
    "Raspberry Pi": ("raspberry pi",),
    "Vertiv": ("vertiv", "liebert"),
    "Huawei Fusion": ("fusionmodule", "fusionserver", "fusioncompute"),
    "OpenWrt": ("openwrt",),
    "pfSense": ("pfsense",),
    "OPNsense": ("opnsense",),
    "Apple": ("apple", "macos"),
    "Intel": ("intel",),
    "AMD": ("amd",),
}
CAMERA_VENDORS = {"Hikvision", "Dahua", "Axis", "Uniview", "Hanwha Vision",
                  "Bosch", "Vivotek", "Reolink", "Avigilon", "Pelco",
                  "Tiandy", "TVT", "Milesight"}
WIFI_VENDORS = {"Ubiquiti", "Cisco", "Cisco Meraki", "Aruba", "HPE", "TP-Link",
                "Ruijie", "Ruckus", "Cambium", "Huawei", "H3C", "Extreme Networks",
                "Netgear", "D-Link", "Zyxel", "Grandstream", "MikroTik"}

def identify_vendor(*values: str) -> str:
    """Choose the most specific known fingerprint, avoiding broad-brand collisions."""
    text = " ".join(str(value or "") for value in values).lower()
    matches = [
        (len(term), vendor)
        for vendor, terms in VENDOR_FINGERPRINTS.items()
        for term in terms
        if term and term in text
    ]
    if not matches:
        return ""
    # Longer signatures are more specific (e.g. Dell EMC before Dell).
    return max(matches, key=lambda item: item[0])[1]

def classify_identity(identity: dict) -> dict:
    description = str(identity.get("sysDescr", "") or "").strip()
    object_id = str(identity.get("sysObjectID", "") or "").strip()
    name = str(identity.get("sysName", "") or "").strip()
    text = description.lower()
    vendor = identify_vendor(description, name)
    if "routeros" in text:
        role = "راوتر أو سويتش أو نقطة وصول"
    elif any(x in text for x in ("network video recorder", "nvr", "camera", "ipc")) or vendor in CAMERA_VENDORS:
        role = "كاميرا أو NVR محتمل"
    elif any(x in text for x in ("wireless access point", "wlan", "wifi", "wi-fi", "access point")):
        role = "نقطة وصول Wi-Fi محتملة"
    elif any(x in text for x in ("switch", "ethernet switch", "campus switch")):
        role = "سويتش شبكة محتمل"
    elif any(x in text for x in ("router", "firewall", "gateway")):
        role = "راوتر أو جدار ناري محتمل"
    elif vendor == "ZKTeco" or any(x in text for x in ("biometric", "attendance terminal")):
        role = "جهاز حضور/بصمة محتمل"
    elif any(x in text for x in ("server", "proliant", "poweredge", "thinksystem", "esxi", "hyper-v")):
        role = "سيرفر محتمل"
    elif vendor:
        role = "جهاز من شركة معروفة؛ نوعه غير محسوم"
    else:
        role = "جهاز شبكة عبر SNMP؛ الشركة غير معروفة"
    return {"vendor": vendor, "model": description[:240],
            "device_type": role, "confidence": 0.86 if vendor else 0.48,
            "evidence": [v for v in (description, object_id, name) if v],
            "identity_source": "SNMP sysDescr/sysName"}

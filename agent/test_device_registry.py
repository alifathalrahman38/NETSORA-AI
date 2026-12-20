import unittest
from device_registry import normalize_observation, merge_observations

class DeviceRegistryTests(unittest.TestCase):
    def test_normalizes_routeros_aliases(self):
        item = normalize_observation({
            "address": "10.29.0.8", "mac-address": "AA-BB-CC-DD-EE-FF",
            "identity": "SW-CORE", "neighbor_board": "CRS326",
            "bridge_port": "ether5", "vlan_id": "20"
        }, "routeros")
        self.assertEqual(item["ip"], "10.29.0.8")
        self.assertEqual(item["mac"], "aa:bb:cc:dd:ee:ff")
        self.assertEqual(item["hostname"], "SW-CORE")
        self.assertEqual(item["model"], "CRS326")
        self.assertEqual(item["vlan_id"], "20")

    def test_merges_same_device_by_mac_across_sources(self):
        devices = merge_observations({
            "routeros": [{"ip": "10.29.0.8", "mac-address": "aa:bb:cc:dd:ee:ff",
                          "identity": "SW-CORE", "neighbor_board": "CRS326"}],
            "snmpv3": [{"ip_address": "10.29.0.8", "mac_address": "AA:BB:CC:DD:EE:FF",
                        "manufacturer": "MikroTik", "model": "CRS326", "status": "up"}],
            "local_discovery": [{"ip": "10.29.0.8", "mac": "aa:bb:cc:dd:ee:ff",
                                 "open_ports": [22, 443]}],
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(set(devices[0]["sources"]),
                         {"routeros", "snmpv3", "local_discovery"})
        self.assertEqual(devices[0]["vendor"], "MikroTik")
        self.assertEqual(devices[0]["model"], "CRS326")

    def test_merges_by_ip_when_mac_missing(self):
        devices = merge_observations({
            "local": [{"ip": "10.29.0.12", "hostname": "printer"}],
            "snmp": [{"ip": "10.29.0.12", "vendor": "HP"}],
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["vendor"], "HP")

    def test_unknown_placeholders_do_not_block_authoritative_enrichment(self):
        devices = merge_observations({
            "android_discovery": [{
                "ip": "10.29.0.8", "mac": "aa:bb:cc:dd:ee:ff",
                "hostname": "اسم غير معروف", "vendor": "غير معروف",
                "type": "نوع غير محدد"
            }],
            "routeros": [{
                "ip": "10.29.0.8", "mac": "aa:bb:cc:dd:ee:ff",
                "identity": "SW-CORE", "vendor": "MikroTik",
                "model": "CRS326", "role": "سويتش مُدار"
            }]
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["hostname"], "SW-CORE")
        self.assertEqual(devices[0]["vendor"], "MikroTik")
        self.assertEqual(devices[0]["model"], "CRS326")
        self.assertEqual(devices[0]["role"], "سويتش مُدار")

    def test_generic_adapter_role_does_not_block_specific_device_classification(self):
        devices = merge_observations({
            "unifi": [{"ip": "10.29.0.44", "mac": "aa:bb:cc:dd:ee:44",
                       "type": "UniFi network device"}],
            "snmpv3": [{"ip": "10.29.0.44", "mac": "aa:bb:cc:dd:ee:44",
                        "device_type": "كاميرا أو NVR محتمل",
                        "vendor": "Hikvision", "model": "Network Video Recorder"}]
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["role"], "كاميرا أو NVR محتمل")
        self.assertEqual(devices[0]["vendor"], "Hikvision")

    def test_snmp_generic_role_does_not_override_unifi_client_role(self):
        devices = merge_observations({
            "snmpv3": [{"ip": "10.29.0.45", "device_type": "جهاز شبكة عبر SNMP"}],
            "unifi": [{"ip": "10.29.0.45", "type": "عميل Wi-Fi"}]
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["role"], "عميل Wi-Fi")

    def test_serial_number_is_preserved_across_sources(self):
        devices = merge_observations({
            "routeros": [{
                "ip": "10.29.0.20", "mac": "aa:bb:cc:dd:ee:20",
                "serial_number": "ABC123"
            }],
            "snmpv3": [{
                "ip": "10.29.0.20", "mac": "aa:bb:cc:dd:ee:20",
                "serial": "ABC123"
            }]
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["serial"], "ABC123")

    def test_invalid_public_ip_is_not_normalized(self):
        item = normalize_observation({"ip": "8.8.8.8", "hostname": "x"}, "test")
        self.assertEqual(item["ip"], "")
        self.assertEqual(item["hostname"], "x")

    def test_conflicting_identifiers_are_preserved_without_merging_devices(self):
        devices = merge_observations({
            "routeros": [{"ip": "10.29.0.8", "mac": "aa:bb:cc:dd:ee:ff"}],
            "snmp": [{"ip": "10.29.0.8", "mac": "11:22:33:44:55:66"}],
        })
        self.assertEqual(len(devices), 2)
        self.assertEqual({row["mac"] for row in devices},
                         {"aa:bb:cc:dd:ee:ff", "11:22:33:44:55:66"})
        self.assertTrue(all(any(c["field"] == "mac" for c in row["conflicts"])
                            for row in devices))

if __name__ == "__main__":
    unittest.main()

import unittest

from device_registry import merge_observations, normalize_observation


class DeviceRegistryEdgeCaseTests(unittest.TestCase):
    def test_same_mac_with_changed_ip_stays_one_device(self):
        devices = merge_observations({
            "routeros": [{
                "ip": "10.29.0.8",
                "mac": "aa:bb:cc:dd:ee:08",
                "hostname": "SW-CORE",
            }],
            "snmpv3": [{
                "ip": "10.29.0.18",
                "mac": "AA-BB-CC-DD-EE-08",
                "model": "CRS326",
            }],
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["mac"], "aa:bb:cc:dd:ee:08")
        self.assertEqual(devices[0]["model"], "CRS326")
        self.assertTrue(any(c["field"] == "ip" for c in devices[0]["conflicts"]))

    def test_empty_alias_does_not_hide_later_mac_alias(self):
        item = normalize_observation({
            "mac": "",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "ip": "10.29.0.9",
        }, "snmpv3")
        self.assertEqual(item["mac"], "aa:bb:cc:dd:ee:ff")

    def test_multicast_mac_is_not_used_as_device_identity(self):
        for mac in ("01:00:5e:00:00:01", "33:33:00:00:00:01",
                    "ff:ff:ff:ff:ff:ff", "00:00:00:00:00:00"):
            with self.subTest(mac=mac):
                row = normalize_observation(
                    {"ip": "10.29.0.11", "mac": mac}, "routeros")
                self.assertEqual(row["mac"], "")

    def test_common_camel_case_and_hardware_mac_aliases(self):
        for key in ("macAddress", "macaddr", "hwaddr", "hardware_address"):
            with self.subTest(key=key):
                row = normalize_observation({
                    "ip": "10.29.0.13", key: "AA-BB-CC-DD-EE-13"
                }, "adapter")
                self.assertEqual(row["mac"], "aa:bb:cc:dd:ee:13")

    def test_invalid_first_mac_alias_does_not_hide_later_valid_alias(self):
        row = normalize_observation({
            "ip": "10.29.0.12",
            "mac": "01:00:5e:00:00:01",
            "mac_address": "AA:BB:CC:DD:EE:12",
        }, "snmpv3")
        self.assertEqual(row["mac"], "aa:bb:cc:dd:ee:12")

    def test_invalid_mac_is_not_used_as_device_identity(self):
        item = normalize_observation({
            "ip": "10.29.0.10",
            "mac": "not-a-mac",
            "hostname": "printer-10",
        }, "local_discovery")
        self.assertEqual(item["mac"], "")
        self.assertEqual(item["hostname"], "printer-10")

    def test_observations_without_identity_are_ignored(self):
        devices = merge_observations({
            "local_discovery": [{"ip": "", "mac": "", "hostname": ""}],
            "snmpv3": [None, "not-a-row"],
        })
        self.assertEqual(devices, [])
    def test_same_ip_with_different_valid_macs_stays_two_devices(self):
        devices = merge_observations({
            "routeros": [{"ip": "10.29.0.40", "mac": "aa:bb:cc:dd:ee:40",
                          "hostname": "old-device"}],
            "snmpv3": [{"ip": "10.29.0.40", "mac": "aa:bb:cc:dd:ee:41",
                        "hostname": "new-device"}],
        })
        self.assertEqual(len(devices), 2)
        self.assertEqual({row["mac"] for row in devices},
                         {"aa:bb:cc:dd:ee:40", "aa:bb:cc:dd:ee:41"})

    def test_link_local_and_multicast_ips_are_not_inventory_identity(self):
        for ip in ("169.254.1.10", "224.0.0.1", "127.0.0.1", "0.0.0.0"):
            with self.subTest(ip=ip):
                row = normalize_observation({"ip": ip, "hostname": "test"}, "local")
                self.assertEqual(row["ip"], "")

    def test_private_ip_is_normalized(self):
        row = normalize_observation({"ip": "10.29.0.99"}, "routeros")
        self.assertEqual(row["ip"], "10.29.0.99")

    def test_source_evidence_is_preserved_across_adapter_merge(self):
        devices = merge_observations({
            "routeros": [{"ip": "10.29.0.50", "mac": "aa:bb:cc:dd:ee:50",
                          "evidence": ["ARP table"]}],
            "snmpv3": [{"ip": "10.29.0.50", "mac": "aa:bb:cc:dd:ee:50",
                        "evidence": ["sysDescr"]}],
        })
        self.assertEqual(len(devices), 1)
        self.assertEqual(set(devices[0]["evidence"]), {"ARP table", "sysDescr"})
        self.assertEqual(set(devices[0]["sources"]), {"routeros", "snmpv3"})



if __name__ == "__main__":
    unittest.main()

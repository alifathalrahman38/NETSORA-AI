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


if __name__ == "__main__":
    unittest.main()

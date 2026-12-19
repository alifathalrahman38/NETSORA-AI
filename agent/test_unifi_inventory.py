"""Unit tests for UniFi inventory normalization (no live controller required)."""
import unittest

from netsora_agent import unifi_observations
from device_registry import merge_observations


class UniFiInventoryTests(unittest.TestCase):
    def test_infrastructure_and_clients_are_normalized(self):
        observations = unifi_observations({
            "devices": [{
                "ip": "10.29.0.2", "mac": "AA:BB:CC:DD:EE:01",
                "name": "U6-Pro-Office", "model": "U6-Pro",
                "type": "uap", "state": "connected", "version": "6.6.77"
            }],
            "clients": [{
                "ip": "10.29.0.20", "mac": "AA:BB:CC:DD:EE:20",
                "hostname": "Teacher-Laptop", "is_wired": False
            }, {
                "ip": "10.29.0.21", "mac": "AA:BB:CC:DD:EE:21",
                "name": "Office-Printer", "is_wired": True
            }]
        })
        self.assertEqual(len(observations["unifi_devices"]), 1)
        self.assertEqual(len(observations["unifi_clients"]), 2)
        self.assertEqual(observations["unifi_devices"][0]["vendor"], "Ubiquiti")
        self.assertEqual(observations["unifi_clients"][0]["type"], "عميل Wi-Fi")
        self.assertEqual(observations["unifi_clients"][1]["type"], "عميل سلكي")
        canonical = merge_observations(observations)
        self.assertEqual(len(canonical), 3)
        self.assertEqual(set(canonical[0]["sources"]), {"unifi_devices"})

    def test_missing_optional_fields_do_not_crash(self):
        observations = unifi_observations({"devices": [{}], "clients": [{}]})
        self.assertEqual(len(observations["unifi_devices"]), 1)
        self.assertEqual(len(observations["unifi_clients"]), 1)

    def test_non_dict_rows_are_ignored(self):
        observations = unifi_observations({"devices": [None, "bad"], "clients": [False]})
        self.assertEqual(observations, {"unifi_devices": [], "unifi_clients": []})


if __name__ == "__main__":
    unittest.main()

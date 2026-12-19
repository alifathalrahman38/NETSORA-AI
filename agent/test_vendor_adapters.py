import unittest
from unifi import validate_controller_host, UniFiClient
from snmpv3 import validate_snmp_target

class VendorAdapterValidationTests(unittest.TestCase):
    def test_unifi_private_ipv4(self):
        self.assertEqual(validate_controller_host("10.29.0.2"), "10.29.0.2")

    def test_unifi_rejects_public_hostname_and_loopback(self):
        for host in ("8.8.8.8", "controller.example.com", "127.0.0.1", "169.254.1.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_controller_host(host)

    def test_unifi_inventory_sanitizer_drops_unknown_fields(self):
        rows = UniFiClient._sanitize([{"mac":"aa:bb", "ip":"10.0.0.2", "x_password":"secret", "nested":{"secret":1}}], ("mac", "ip", "x_password", "nested"))
        self.assertEqual(rows, [{"mac":"aa:bb", "ip":"10.0.0.2"}])

    def test_snmp_private_ipv4_and_port(self):
        self.assertEqual(validate_snmp_target("10.29.0.3"), "10.29.0.3")
        with self.assertRaises(ValueError):
            validate_snmp_target("10.29.0.3", 1161)

    def test_snmp_rejects_public_and_special_targets(self):
        for host in ("1.1.1.1", "127.0.0.1", "224.0.0.1", "169.254.1.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_snmp_target(host)

if __name__ == "__main__":
    unittest.main()

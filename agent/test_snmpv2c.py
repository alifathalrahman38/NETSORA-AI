import unittest
from snmpv2c import SNMPv2cClient, validate_snmp_target

class SNMPv2cTests(unittest.TestCase):
    def test_requires_read_only_community_value(self):
        with self.assertRaises(ValueError):
            SNMPv2cClient("192.168.1.10", "")

    def test_rejects_public_target(self):
        with self.assertRaises(ValueError):
            SNMPv2cClient("8.8.8.8", "readonly")

    def test_accepts_private_target_and_community(self):
        client = SNMPv2cClient("192.168.1.10", "readonly")
        self.assertEqual(client.host, "192.168.1.10")
        self.assertEqual(client.community, "readonly")

    def test_only_standard_snmp_port(self):
        with self.assertRaises(ValueError):
            SNMPv2cClient("192.168.1.10", "readonly", port=1161)

if __name__ == "__main__":
    unittest.main()

import unittest
import ipaddress
from netsora_agent import validate_network, validate_monitor_targets, classify, vendor_from_mac, validate_agent_host

class DiscoveryTests(unittest.TestCase):
    def test_agent_host_header_is_loopback_only(self):
        self.assertTrue(validate_agent_host("localhost:8765"))
        self.assertTrue(validate_agent_host("127.0.0.1:8765"))
        self.assertFalse(validate_agent_host("netsora.example.com"))
        self.assertFalse(validate_agent_host("10.29.0.5:8765"))

    def test_school_size_subnet_is_allowed(self):
        network = validate_network("10.29.0.1/21")
        self.assertEqual(str(network), "10.29.0.0/21")
        self.assertEqual(network.num_addresses - 2, 2046)

    def test_larger_subnet_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_network("10.29.0.0/20")

    def test_public_subnet_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_network("8.8.8.0/24")

    def test_monitor_accepts_private_ipv4(self):
        self.assertEqual(validate_monitor_targets(["10.29.0.1", "192.168.1.2"]), ["10.29.0.1", "192.168.1.2"])

    def test_monitor_deduplicates_addresses(self):
        self.assertEqual(validate_monitor_targets(["10.29.0.1", "10.29.0.1"]), ["10.29.0.1"])

    def test_monitor_rejects_public_address(self):
        with self.assertRaises(ValueError):
            validate_monitor_targets(["8.8.8.8"])

    def test_monitor_rejects_large_batch(self):
        with self.assertRaises(ValueError):
            validate_monitor_targets(["10.0.0.1"] * 101)

    def test_attendance_port_is_only_a_likely_match(self):
        label, confidence, evidence = classify([4370], "")
        self.assertIn("حضور/بصمة محتمل", label)
        self.assertLess(confidence, 1.0)
        self.assertIn("يلزم تأكيد", evidence)

    def test_attendance_hostname_is_strong_hint(self):
        label, confidence, evidence = classify([], "ZKTeco-FrontGate")
        self.assertIn("حضور/بصمة محتمل", label)
        self.assertGreaterEqual(confidence, 0.9)
        self.assertIn("اسم الجهاز", evidence)

    def test_camera_hostname_is_hint(self):
        label, confidence, evidence = classify([], "school-nvr-01")
        self.assertIn("كاميرا IP أو NVR محتمل", label)
        self.assertLess(confidence, 1.0)

    def test_mikrotik_oui(self):
        self.assertEqual(vendor_from_mac("00:0c:42:aa:bb:cc"), "MikroTik")

if __name__ == "__main__":
    unittest.main()

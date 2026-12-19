"""Safety regression tests for vendor adapters (no live network calls)."""
import unittest

from routeros import RouterOSClient, validate_router_host, validate_router_port
from unifi import validate_controller_host


class AdapterSafetyTests(unittest.TestCase):
    def test_routeros_accepts_private_ipv4_only(self):
        self.assertEqual(validate_router_host("10.29.0.1"), "10.29.0.1")
        for host in ("8.8.8.8", "router.example.com", "127.0.0.1", "169.254.1.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_router_host(host)

    def test_routeros_requires_api_ssl_port(self):
        self.assertEqual(validate_router_port(8729), 8729)
        for port in (8728, 80, 443, 8291, "8728"):
            with self.subTest(port=port), self.assertRaises(ValueError):
                validate_router_port(port)

    def test_routeros_client_rejects_non_read_only_commands(self):
        client = RouterOSClient("10.29.0.1", "netsora-readonly", "not-a-real-password")
        with self.assertRaises(ValueError):
            client.read("/system/reboot")

    def test_unifi_accepts_private_ipv4_only(self):
        self.assertEqual(validate_controller_host("192.168.1.10"), "192.168.1.10")
        for host in ("1.1.1.1", "udm.example.com", "127.0.0.1", "224.0.0.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_controller_host(host)


if __name__ == "__main__":
    unittest.main()

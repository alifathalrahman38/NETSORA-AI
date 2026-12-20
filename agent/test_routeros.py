import unittest
from routeros import encode_length, encode_sentence, parse_sentence, READ_ONLY_COMMANDS, validate_router_host, validate_router_port, enrich_bridge_port_details, classify_neighbor_observation

class RouterOSProtocolTests(unittest.TestCase):
    def test_private_lan_host_is_accepted(self):
        self.assertEqual(validate_router_host("10.29.0.1"), "10.29.0.1")

    def test_public_or_hostname_target_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_router_host("8.8.8.8")
        with self.assertRaises(ValueError):
            validate_router_host("router.example.com")

    def test_loopback_target_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_router_host("127.0.0.1")

    def test_only_api_ssl_port_is_allowed(self):
        self.assertEqual(validate_router_port(8729), 8729)
        for port in (8728, 8291, 80, 443, 0, 65536):
            with self.subTest(port=port), self.assertRaises(ValueError):
                validate_router_port(port)

    def test_reserved_and_multicast_hosts_are_rejected(self):
        for host in ("0.0.0.0", "224.0.0.1", "169.254.1.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_router_host(host)

    def test_length_encoding_boundaries(self):
        self.assertEqual(encode_length(127), b"\x7f")
        self.assertEqual(encode_length(128), b"\x80\x80")
        self.assertEqual(encode_length(16384), b"\xc0\x40\x00")

    def test_sentence_ends_with_zero_length(self):
        encoded = encode_sentence(["/system/identity/print"])
        self.assertTrue(encoded.endswith(b"\x00"))

    def test_parse_reply_attributes(self):
        row = parse_sentence(["!re", "=name=School-Core", "=version=6.49.17"])
        self.assertEqual(row["type"], "!re")
        self.assertEqual(row["name"], "School-Core")
        self.assertEqual(row["version"], "6.49.17")

    def test_bridge_port_facts_are_added_to_learned_devices(self):
        devices = [{"ip": "10.29.0.25", "bridge_port": "ether5"}]
        ports = [{
            "interface": "ether5", "bridge": "br-school", "pvid": "20",
            "hw": "yes", "edge": "yes", "disabled": "false", "role": "designated-port"
        }]
        enriched = enrich_bridge_port_details(devices, ports)
        self.assertEqual(enriched[0]["bridge_port_bridge"], "br-school")
        self.assertEqual(enriched[0]["bridge_port_pvid"], "20")
        self.assertEqual(enriched[0]["bridge_port_hw"], "yes")
        self.assertEqual(enriched[0]["bridge_port_edge"], "yes")
        self.assertEqual(enriched[0]["bridge_port_role"], "designated-port")

    def test_neighbor_classification_requires_explicit_vendor_evidence(self):
        kind, confidence, evidence = classify_neighbor_observation(
            "MikroTik", "RB3011UiAS", "school-core")
        self.assertEqual(kind, "MikroTik / RouterOS")
        self.assertGreaterEqual(confidence, 0.95)
        self.assertIn("RB3011UiAS", evidence)
        unknown, score, _ = classify_neighbor_observation("", "", "unknown")
        self.assertEqual(score, 0.0)
        self.assertIn("غير محدد", unknown)
    def test_allowlist_contains_only_print_commands(self):
        self.assertTrue(READ_ONLY_COMMANDS)
        self.assertTrue(all(command.endswith("/print") for command in READ_ONLY_COMMANDS))
        self.assertNotIn("/system/reboot", READ_ONLY_COMMANDS)
        self.assertNotIn("/ip/address/add", READ_ONLY_COMMANDS)
        self.assertIn("/ip/arp/print", READ_ONLY_COMMANDS)
        self.assertIn("/ip/dhcp-server/lease/print", READ_ONLY_COMMANDS)
        self.assertIn("/ip/neighbor/print", READ_ONLY_COMMANDS)
        self.assertIn("/interface/bridge/host/print", READ_ONLY_COMMANDS)
        self.assertIn("/interface/bridge/port/print", READ_ONLY_COMMANDS)


    def test_bridge_hosts_reject_group_and_placeholder_macs(self):
        from routeros import merge_bridge_host_observations
        rows = [
            {"mac-address": "01:00:5e:00:00:01", "on-interface": "ether1"},
            {"mac-address": "33:33:00:00:00:01", "on-interface": "ether2"},
            {"mac-address": "00:00:00:00:00:00", "on-interface": "ether3"},
            {"mac-address": "ff:ff:ff:ff:ff:ff", "on-interface": "ether4"},
            {"mac-address": "not-a-mac", "on-interface": "ether5"},
        ]
        self.assertEqual(merge_bridge_host_observations([], rows), [])

    def test_bridge_host_invalid_mac_does_not_enrich_device(self):
        from routeros import merge_bridge_host_observations
        devices = [{"ip": "10.29.0.30", "mac": "aa:bb:cc:dd:ee:30"}]
        result = merge_bridge_host_observations(devices, [{
            "mac-address": "01:00:5e:00:00:01", "on-interface": "ether9"
        }])
        self.assertEqual(len(result), 1)
        self.assertNotIn("bridge_port", result[0])

    def test_bridge_hosts_create_mac_only_devices_without_arp_or_dhcp(self):
        from routeros import merge_bridge_host_observations
        devices = merge_bridge_host_observations([], [{
            "mac-address": "AA-BB-CC-DD-EE-FF", "bridge": "br-school",
            "on-interface": "ether7", "vid": "30", "flags": "D"
        }])
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["mac"], "aa:bb:cc:dd:ee:ff")
        self.assertEqual(devices[0]["ip"], "")
        self.assertEqual(devices[0]["bridge_port"], "ether7")
        self.assertEqual(devices[0]["vlan_id"], "30")
        self.assertIn("Bridge table", devices[0]["source"])

    def test_bridge_hosts_enrich_existing_arp_device_without_duplicate(self):
        from routeros import merge_bridge_host_observations
        devices = merge_bridge_host_observations([{
            "ip": "10.29.0.25", "mac": "aa:bb:cc:dd:ee:ff", "source": "ARP"
        }], [{
            "mac-address": "AA:BB:CC:DD:EE:FF", "bridge": "br-school",
            "on-interface": "ether5", "vid": "20"
        }])
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["ip"], "10.29.0.25")
        self.assertEqual(devices[0]["bridge_port"], "ether5")
        self.assertEqual(devices[0]["vlan_id"], "20")
        self.assertIn("Bridge table", devices[0]["source"])

if __name__ == "__main__":
    unittest.main()

import unittest
import importlib.util
import ipaddress
import time
from unittest.mock import patch
from netsora_agent import VERSION, validate_network, validate_monitor_targets, classify, vendor_from_mac, validate_agent_host, validate_agent_origin, capabilities_payload, detect_local_networks, auto_detect_network, ping_detailed, detect_attendance_devices
from large_scale_discovery import _validate_scope, start_discovery_job, get_discovery_job

class LargeScopeDiscoveryTests(unittest.TestCase):
    def test_large_private_scope_is_split_into_safe_scan_units(self):
        units, total = _validate_scope(["10.40.0.0/20"])
        self.assertEqual(len(units), 2)
        self.assertEqual(total, 4092)
        self.assertTrue(all(ipaddress.ip_network(x).prefixlen >= 21 for x in units))

    def test_large_scope_rejects_more_than_one_million_addresses(self):
        with self.assertRaises(ValueError):
            _validate_scope(["10.0.0.0/8"])

    def test_large_scope_rejects_overlapping_networks(self):
        with self.assertRaises(ValueError):
            _validate_scope(["10.40.0.0/20", "10.40.1.0/24"])

    def test_large_scope_job_reports_incremental_completion(self):
        job = start_discovery_job(["10.41.0.0/21"], lambda cidr: [{"ip": "10.41.0.1", "cidr": cidr}])
        for _ in range(100):
            current = get_discovery_job(job["job_id"])
            if current["status"] in ("completed", "failed", "cancelled"):
                break
            time.sleep(0.01)
        self.assertEqual(current["status"], "completed")
        self.assertEqual(current["completed_units"], 1)
        self.assertEqual(current["devices_found"], 1)


    def test_large_scope_results_are_paginated(self):
        rows = [{"ip": "10.41.0." + str(i)} for i in range(1, 4)]
        job = start_discovery_job(["10.42.0.0/21"], lambda cidr: rows)
        for _ in range(100):
            current = get_discovery_job(job["job_id"], offset=0, limit=1)
            if current["status"] == "completed":
                break
            time.sleep(0.01)
        first = get_discovery_job(job["job_id"], offset=0, limit=2)
        second = get_discovery_job(job["job_id"], offset=2, limit=2)
        self.assertEqual(first["devices_page_count"], 2)
        self.assertTrue(first["devices_has_more"])
        self.assertEqual(second["devices_page_count"], 1)
        self.assertFalse(second["devices_has_more"])
        self.assertEqual(first["devices_stored"], 3)

    def test_large_scope_result_page_size_is_bounded(self):
        job = start_discovery_job(["10.43.0.0/21"], lambda cidr: [])
        with self.assertRaises(ValueError):
            get_discovery_job(job["job_id"], offset=0, limit=1001)


class DiscoveryTests(unittest.TestCase):
    def test_agent_version_matches_android_release(self):
        self.assertEqual(VERSION, "2.5.10")

    def test_agent_host_header_is_loopback_only(self):
        self.assertTrue(validate_agent_host("localhost:8765"))
        self.assertTrue(validate_agent_host("127.0.0.1:8765"))
        self.assertFalse(validate_agent_host("netsora.example.com"))
        self.assertFalse(validate_agent_host("10.29.0.5:8765"))

    def test_agent_accepts_only_trusted_ui_origins(self):
        self.assertTrue(validate_agent_origin("https://alifathalrahman38.github.io"))
        self.assertTrue(validate_agent_origin("http://localhost:8000"))
        self.assertFalse(validate_agent_origin(""))
        self.assertFalse(validate_agent_origin("https://attacker.example"))
        self.assertFalse(validate_agent_origin("null"))

    def test_capabilities_do_not_claim_remote_access_is_ready(self):
        caps = capabilities_payload()
        self.assertEqual(caps["remote_access"]["enabled"], False)
        self.assertEqual(caps["remote_access"]["status"], "not_configured")
        self.assertIn("pairing", caps["remote_access"]["reason"])
        self.assertFalse(caps["device_management"])

    def test_snmp_capability_matches_optional_dependency_installation(self):
        caps = capabilities_payload()
        self.assertEqual(caps["snmp"]["available"], importlib.util.find_spec("pysnmp") is not None)
        self.assertIn(caps["snmp"]["status"], ("installed", "optional_dependency_missing"))

    def test_capabilities_keep_vendor_adapters_read_only(self):
        caps = capabilities_payload()
        self.assertEqual(caps["routeros_api_ssl"]["mode"], "read_only")
        self.assertEqual(caps["unifi_api"]["mode"], "read_only")
        self.assertEqual(caps["snmp"]["mode"], "read_only")

    def test_local_network_detector_returns_valid_network_records(self):
        for row in detect_local_networks():
            self.assertIn("cidr", row)
            self.assertIn("local_ip", row)
            network = validate_network(row["cidr"])
            self.assertIn(ipaddress.ip_address(row["local_ip"]), network)

    def test_auto_detect_refuses_ambiguous_multiple_interfaces(self):
        from unittest.mock import patch
        rows = [
            {"cidr": "10.1.0.0/24", "local_ip": "10.1.0.2", "interface": "eth0"},
            {"cidr": "10.2.0.0/24", "local_ip": "10.2.0.2", "interface": "eth1"},
        ]
        with patch("netsora_agent.detect_local_networks", return_value=rows), \
             patch("netsora_agent.socket.socket") as sock:
            sock.return_value.getsockname.return_value = ("192.168.1.2", 0)
            with self.assertRaises(ValueError):
                auto_detect_network()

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
    def test_loopback_and_link_local_networks_are_rejected(self):
        for cidr in ("127.0.0.0/24", "169.254.1.0/24"):
            with self.subTest(cidr=cidr), self.assertRaises(ValueError):
                validate_network(cidr)

    def test_network_rejects_ipv6(self):
        with self.assertRaises(ValueError):
            validate_network("fd00::/64")
    def test_network_rejects_special_ipv4_ranges(self):
        for cidr in ("0.0.0.0/24", "224.0.0.0/24", "240.0.0.0/24"):
            with self.subTest(cidr=cidr), self.assertRaises(ValueError):
                validate_network(cidr)

    def test_monitor_rejects_special_ipv4_addresses(self):
        for host in ("0.0.0.0", "224.0.0.1", "240.0.0.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_monitor_targets([host])

    def test_monitor_accepts_cgnat_private_scope_only_if_python_marks_private(self):
        # CGNAT is not a normal RFC1918 LAN target; reject it explicitly.
        with self.assertRaises(ValueError):
            validate_monitor_targets(["100.64.0.1"])

    def test_discovery_prefix_limit_is_enforced(self):
        for cidr in ("10.0.0.0/20", "172.16.0.0/16", "192.168.0.0/16"):
            with self.subTest(cidr=cidr), self.assertRaises(ValueError):
                validate_network(cidr)

    def test_capabilities_report_scan_and_monitor_limits(self):
        limits = capabilities_payload()["limits"]
        self.assertEqual(limits["max_single_scan_prefix"], 21)
        self.assertEqual(limits["max_single_scan_hosts"], 2046)
        self.assertEqual(limits["max_discovery_scope_addresses"], 1_000_000)
        self.assertEqual(limits["max_discovery_scope_networks"], 256)
        self.assertEqual(limits["max_monitor_targets_per_request"], 100)

    def test_monitor_accepts_private_ipv4(self):
        self.assertEqual(validate_monitor_targets(["10.29.0.1", "192.168.1.2"]), ["10.29.0.1", "192.168.1.2"])

    def test_monitor_deduplicates_addresses(self):
        self.assertEqual(validate_monitor_targets(["10.29.0.1", "10.29.0.1"]), ["10.29.0.1"])

    def test_monitor_rejects_public_address(self):
        with self.assertRaises(ValueError):
            validate_monitor_targets(["8.8.8.8"])
    def test_monitor_rejects_loopback_and_link_local(self):
        for host in ("127.0.0.1", "169.254.1.1"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                validate_monitor_targets([host])

    def test_monitor_rejects_empty_batch(self):
        with self.assertRaises(ValueError):
            validate_monitor_targets([])

    def test_monitor_rejects_large_batch(self):
        with self.assertRaises(ValueError):
            validate_monitor_targets(["10.0.0.1"] * 101)

    def test_detailed_ping_reports_loss_and_statistics(self):
        with patch("netsora_agent.ping", side_effect=[True, False, True, True]):
            result = ping_detailed("10.29.0.1", 4)
        self.assertEqual(result["sent"], 4)
        self.assertEqual(result["received"], 3)
        self.assertEqual(result["packet_loss_percent"], 25.0)
        self.assertEqual(result["status"], "يستجيب")

    def test_detailed_ping_rejects_public_targets_and_bad_count(self):
        with self.assertRaises(ValueError):
            ping_detailed("8.8.8.8", 4)
        with self.assertRaises(ValueError):
            ping_detailed("10.29.0.1", 11)

    def test_attendance_detection_keeps_model_unconfirmed(self):
        with patch("netsora_agent.probe", return_value={
            "ip": "10.29.0.31", "hostname": "", "mac": "",
            "open_ports": [4370]}):
            rows = detect_attendance_devices(["10.29.0.31"])
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["model"])
        self.assertIn("4370", rows[0]["evidence"][1])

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

    def test_randomized_mac_does_not_claim_a_vendor(self):
        self.assertIn("عشوائي", vendor_from_mac("02:11:22:33:44:55"))

    def test_multicast_mac_is_not_classified_as_a_device_vendor(self):
        self.assertIn("متعدد الإرسال", vendor_from_mac("01:00:5e:00:00:01"))

    def test_invalid_mac_is_rejected_for_vendor_lookup(self):
        self.assertEqual(vendor_from_mac("not-a-mac"), "MAC غير صالح")

if __name__ == "__main__":
    unittest.main()

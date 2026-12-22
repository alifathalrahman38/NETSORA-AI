import unittest
from ai_diagnostics import diagnose, detect_anomalies

class AIDiagnosticsTests(unittest.TestCase):
    def test_empty_snapshot_does_not_invent_faults(self):
        result = diagnose({"devices": [], "metrics": {}})
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["actions_executed"], 0)

    def test_packet_loss_is_evidence_linked(self):
        result = diagnose({"devices": [], "metrics": {"packet_loss_percent": 12}})
        self.assertEqual(result["findings"][0]["id"], "packet_loss")
        self.assertIn("12%", result["findings"][0]["observed_facts"][0])
        self.assertEqual(result["actions_executed"], 0)

    def test_icmp_offline_is_not_claimed_as_device_down(self):
        result = diagnose({"devices": [{"ip": "192.168.1.20", "status": "offline"}], "metrics": {}})
        self.assertIn("لا يثبت", result["findings"][0]["caveat"])

    def test_device_ping_latency_is_reported_with_device_identity(self):
        result = diagnose({"devices": [{
            "ip": "10.0.0.8", "vendor": "Example", "model": "AP-1",
            "ping_latency_ms": 220, "source": "SNMP"
        }], "metrics": {}})
        finding = next(x for x in result["findings"] if x["id"] == "device_high_latency")
        self.assertEqual(finding["asset"], "10.0.0.8")
        self.assertTrue(any("AP-1" in fact for fact in finding["observed_facts"]))

    def test_interface_down_is_flagged_as_advisory(self):
        result = diagnose({"devices": [{
            "ip": "10.0.0.9", "interface": "ether5", "port_status": "down"
        }], "metrics": {}})
        self.assertEqual(result["findings"][0]["id"], "interface_down")
        self.assertEqual(result["actions_executed"], 0)

    def test_arabic_ping_response_is_recognized_as_reachable(self):
        result = diagnose({"devices": [{"ip": "10.0.0.10", "status": "يستجيب"}], "metrics": {}})
        self.assertEqual(result["findings"], [])

    def test_rejects_oversized_device_list(self):
        with self.assertRaises(ValueError):
            diagnose({"devices": [{}] * 2001})

    def test_rejects_bad_metrics(self):
        with self.assertRaises(ValueError):
            diagnose({"devices": [], "metrics": []})


    def test_historical_latency_spike_is_flagged(self):
        history = [{"latency_ms": 20} for _ in range(5)] + [{"latency_ms": 250}]
        result = detect_anomalies(history)
        self.assertEqual(result["status"], "anomaly_detected")
        self.assertEqual(result["anomalies"][0]["metric"], "latency_ms")
        self.assertEqual(result["actions_executed"], 0)

    def test_small_latency_variation_is_not_flagged(self):
        history = [{"latency_ms": 20} for _ in range(5)] + [{"latency_ms": 22}]
        self.assertEqual(detect_anomalies(history)["anomalies"], [])

    def test_missing_history_is_not_treated_as_zero(self):
        result = detect_anomalies([{}, {}, {}, {}, {}])
        self.assertEqual(result["anomalies"], [])
        self.assertEqual(result["status"], "no_confirmed_anomaly")

    def test_rejects_oversized_history(self):
        with self.assertRaises(ValueError):
            detect_anomalies([{}] * 5001)

    def test_rejects_invalid_minimum_sample_count(self):
        with self.assertRaises(ValueError):
            detect_anomalies([], min_samples=2)

if __name__ == "__main__":
    unittest.main()

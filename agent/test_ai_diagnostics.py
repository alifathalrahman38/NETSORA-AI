import unittest
from ai_diagnostics import diagnose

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

    def test_rejects_oversized_device_list(self):
        with self.assertRaises(ValueError):
            diagnose({"devices": [{}] * 2001})

    def test_rejects_bad_metrics(self):
        with self.assertRaises(ValueError):
            diagnose({"devices": [], "metrics": []})

if __name__ == "__main__":
    unittest.main()

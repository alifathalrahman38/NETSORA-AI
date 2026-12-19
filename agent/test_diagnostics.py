import unittest

from main import build_diagnostics


class DiagnosticsTests(unittest.TestCase):
    def test_reports_high_cpu_and_low_memory(self):
        snapshot = {
            "resource": {
                "cpu-load": "91",
                "total-memory": "1000",
                "free-memory": "50",
            },
            "interfaces": [],
            "default_routes": [{"active": True, "disabled": False}],
        }
        codes = {item["code"] for item in build_diagnostics(snapshot)}
        self.assertIn("HIGH_CPU", codes)
        self.assertIn("LOW_MEMORY", codes)

    def test_reports_missing_default_route(self):
        snapshot = {
            "resource": {"cpu-load": "10", "total-memory": "1000", "free-memory": "800"},
            "interfaces": [{"name": "ether1", "running": False, "disabled": False}],
            "default_routes": [],
        }
        codes = {item["code"] for item in build_diagnostics(snapshot)}
        self.assertIn("NO_ACTIVE_DEFAULT_ROUTE", codes)
        self.assertIn("INTERFACE_DOWN", codes)

    def test_clean_snapshot_returns_ok(self):
        snapshot = {
            "resource": {"cpu-load": "10", "total-memory": "1000", "free-memory": "800"},
            "interfaces": [{"name": "ether1", "running": True, "disabled": False}],
            "default_routes": [{"active": True, "disabled": False}],
        }
        findings = build_diagnostics(snapshot)
        self.assertEqual([item["code"] for item in findings], ["NO_BASIC_ALERTS"])


if __name__ == "__main__":
    unittest.main()

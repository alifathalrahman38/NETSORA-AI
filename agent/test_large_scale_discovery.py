"""Regression and safety tests for bounded large-scope discovery jobs."""
import threading
import time
import unittest

from large_scale_discovery import (
    MAX_RESULT_ROWS,
    _validate_scope,
    start_discovery_job,
    get_discovery_job,
    cancel_discovery_job,
)


class LargeScaleDiscoverySafetyTests(unittest.TestCase):
    def wait_for_terminal(self, job_id, timeout=3.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = get_discovery_job(job_id)
            if job and job["status"] in ("completed", "failed", "cancelled"):
                return job
            time.sleep(0.01)
        self.fail("Discovery job did not reach a terminal state.")

    def test_rejects_public_special_and_ipv6_ranges(self):
        for cidr in ("8.8.8.0/24", "127.0.0.0/8", "169.254.0.0/16",
                     "224.0.0.0/24", "2001:db8::/64"):
            with self.subTest(cidr=cidr), self.assertRaises(ValueError):
                _validate_scope([cidr])

    def test_accepts_exact_private_host_scope(self):
        units, total = _validate_scope(["10.29.0.7/32"])
        self.assertEqual(units, ["10.29.0.7/32"])
        self.assertEqual(total, 1)

    def test_counts_actual_hosts_after_splitting_wide_ranges_into_slash_21_units(self):
        units, total = _validate_scope(["10.64.0.0/20"])
        self.assertEqual(len(units), 2)
        self.assertEqual(total, 4092)

    def test_counts_slash_21_and_point_to_point_host_ranges(self):
        self.assertEqual(_validate_scope(["10.65.0.0/21"])[1], 2046)
        self.assertEqual(_validate_scope(["10.65.0.0/31"])[1], 2)
        self.assertEqual(_validate_scope(["10.65.0.1/32"])[1], 1)

    def test_rejects_empty_and_excessive_scope_lists(self):
        with self.assertRaises(ValueError):
            _validate_scope([])
        with self.assertRaises(ValueError):
            _validate_scope(["10.0.0.1/32"] * 257)

    def test_cancellation_stops_before_next_scan_unit(self):
        entered = threading.Event()
        release = threading.Event()
        calls = []

        def scanner(cidr):
            calls.append(cidr)
            entered.set()
            release.wait(2)
            return []

        job = start_discovery_job(["10.60.0.0/20"], scanner)
        self.assertTrue(entered.wait(1))
        cancelling = cancel_discovery_job(job["job_id"])
        self.assertEqual(cancelling["status"], "cancelling")
        release.set()
        final = self.wait_for_terminal(job["job_id"])
        self.assertEqual(final["status"], "cancelled")
        self.assertEqual(len(calls), 1)

    def test_scanner_exception_marks_job_failed_without_crashing_agent(self):
        def broken_scanner(_cidr):
            raise RuntimeError("simulated adapter failure")

        job = start_discovery_job(["10.61.0.0/21"], broken_scanner)
        final = self.wait_for_terminal(job["job_id"])
        self.assertEqual(final["status"], "failed")
        self.assertIn("simulated adapter failure", final["error"])

    def test_result_storage_cap_is_enforced(self):
        rows = [{"ip": "10.62.0.1", "n": n} for n in range(MAX_RESULT_ROWS + 1)]
        job = start_discovery_job(["10.62.0.0/21"], lambda _cidr: rows)
        final = self.wait_for_terminal(job["job_id"])
        self.assertEqual(final["status"], "completed")
        self.assertEqual(final["devices_stored"], MAX_RESULT_ROWS)
        self.assertTrue(final["truncated"])
        self.assertEqual(final["devices_found"], MAX_RESULT_ROWS + 1)

    def test_terminal_job_cannot_be_cancelled_or_mutated(self):
        job = start_discovery_job(["10.63.0.0/21"], lambda _cidr: [])
        self.wait_for_terminal(job["job_id"])
        cancelled = cancel_discovery_job(job["job_id"])
        self.assertEqual(cancelled["status"], "completed")


if __name__ == "__main__":
    unittest.main()

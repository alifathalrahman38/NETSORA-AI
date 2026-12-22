import unittest
from unittest.mock import patch

import management_actions as management


class FakeRouterOS:
    def __init__(self, host, username, password, **kwargs):
        self.host, self.username = host, username

    def read(self, command):
        if command == "/system/identity/print":
            return [{"name": "router-old"}]
        if command == "/interface/print":
            return [{".id": "*1", "name": "ether2", "comment": "uplink"}]
        raise AssertionError("Unexpected read command")


class TestManagementApprovals(unittest.TestCase):
    def setUp(self):
        with management._LOCK:
            management._PENDING.clear()

    def test_proposal_is_preview_only_and_does_not_store_password(self):
        with patch.object(management, "RouterOSClient", FakeRouterOS):
            result = management.propose_routeros_action(
                "192.168.1.1", "operator", "super-secret",
                "routeros.identity.rename", {"name": "school-edge"})
        self.assertTrue(result["approval_required"])
        self.assertEqual(result["change"]["before"], "router-old")
        self.assertEqual(result["change"]["after"], "school-edge")
        pending = management._PENDING[result["proposal_id"]]
        self.assertNotIn("password", pending)
        self.assertEqual(pending["state"], "pending")

    def test_action_is_consumed_and_verified_after_explicit_execution(self):
        with patch.object(management, "RouterOSClient", FakeRouterOS):
            proposal = management.propose_routeros_action(
                "192.168.1.1", "operator", "secret",
                "routeros.identity.rename", {"name": "school-edge"})
        with patch.object(management, "RouterOSClient", FakeRouterOS), \
             patch.object(management, "_apply") as apply, \
             patch.object(management, "_read_after", return_value={"name": "school-edge"}):
            result = management.execute_approved_action(
                proposal["proposal_id"], "192.168.1.1", "operator", "secret")
        self.assertTrue(result["verified"])
        apply.assert_called_once()
        with self.assertRaises(ValueError):
            management.execute_approved_action(
                proposal["proposal_id"], "192.168.1.1", "operator", "secret")

    def test_approval_is_bound_to_target_and_account(self):
        with patch.object(management, "RouterOSClient", FakeRouterOS):
            proposal = management.propose_routeros_action(
                "192.168.1.1", "operator", "secret",
                "routeros.identity.rename", {"name": "school-edge"})
        with self.assertRaises(ValueError):
            management.execute_approved_action(
                proposal["proposal_id"], "192.168.1.2", "operator", "secret")
        with self.assertRaises(ValueError):
            management.execute_approved_action(
                proposal["proposal_id"], "192.168.1.1", "other-user", "secret")

    def test_unimplemented_actions_are_rejected(self):
        with patch.object(management, "RouterOSClient", FakeRouterOS):
            with self.assertRaises(ValueError):
                management.propose_routeros_action(
                    "192.168.1.1", "operator", "secret",
                    "routeros.system.reboot", {})

    def test_interface_comment_preview_uses_exact_interface(self):
        with patch.object(management, "RouterOSClient", FakeRouterOS):
            result = management.propose_routeros_action(
                "192.168.1.1", "operator", "secret",
                "routeros.interface.set_comment",
                {"interface": "ether2", "comment": "Uplink to core"})
        self.assertEqual(result["change"]["before"], "uplink")
        self.assertEqual(result["change"]["after"], "Uplink to core")
        self.assertTrue(result["rollback"]["available"])


if __name__ == "__main__":
    unittest.main()

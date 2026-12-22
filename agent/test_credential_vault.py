import json
import tempfile
import unittest
from pathlib import Path

from credential_vault import CredentialVault


class TestCredentialVault(unittest.TestCase):
    class FakeVault(CredentialVault):
        def _crypt(self, raw: bytes, *, decrypt: bool) -> bytes:
            # Test-only reversible stand-in; production uses Windows DPAPI.
            return bytes(value ^ 0x5A for value in raw)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "vault.json"
        self.vault = self.FakeVault(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_save_load_and_delete(self):
        secret = {"username": "operator", "password": "not-for-logs"}
        self.vault.save("routeros:192.168.1.1", secret)
        self.assertEqual(self.vault.load("routeros:192.168.1.1"), secret)
        self.assertTrue(self.vault.delete("routeros:192.168.1.1"))
        self.assertIsNone(self.vault.load("routeros:192.168.1.1"))
        self.assertFalse(self.vault.delete("routeros:192.168.1.1"))

    def test_persisted_file_does_not_contain_plaintext(self):
        secret = {"username": "operator", "password": "secret-password-123"}
        self.vault.save("unifi:192.168.1.2", secret)
        raw = self.path.read_text(encoding="utf-8")
        self.assertNotIn("secret-password-123", raw)
        self.assertNotIn("operator", raw)
        self.assertEqual(json.loads(raw)["schema"], 1)

    def test_invalid_record_ids_are_rejected(self):
        for record_id in ("", "../credentials", "router host", "x" * 97):
            with self.subTest(record_id=record_id):
                with self.assertRaises(ValueError):
                    self.vault.save(record_id, {"password": "x"})

    def test_empty_and_oversized_credentials_are_rejected(self):
        with self.assertRaises(ValueError):
            self.vault.save("test:device", {})
        with self.assertRaises(ValueError):
            self.vault.save("test:device", {"password": "x" * 33000})


if __name__ == "__main__":
    unittest.main()

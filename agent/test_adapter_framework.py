import unittest

from adapter_framework import (
    AdapterContext, AdapterRegistry, AdapterSpec, DEFAULT_REGISTRY,
    normalize_observation, resolve_capability_state,
)


class AdapterFrameworkTests(unittest.TestCase):
    def test_default_registry_separates_implemented_connectors_from_profiles(self):
        implemented = {row["id"] for row in DEFAULT_REGISTRY.list(implemented_only=True)}
        self.assertTrue({"routeros", "unifi", "snmpv3", "onvif-discovery"} <= implemented)
        self.assertNotIn("hikvision", implemented)
        self.assertEqual(DEFAULT_REGISTRY.get("hikvision").vendors, ("Hikvision",))

    def test_capability_states_are_conservative_and_distinguish_failure_modes(self):
        self.assertEqual(resolve_capability_state(connector_implemented=False),
                         "connector_not_implemented")
        self.assertEqual(resolve_capability_state(connector_implemented=True, reachable=False),
                         "temporarily_unreachable")
        self.assertEqual(resolve_capability_state(
            connector_implemented=True, reachable=True, credentials_present=False),
            "available_with_permissions")
        self.assertEqual(resolve_capability_state(
            connector_implemented=True, reachable=True, model_supported=False),
            "unsupported_by_model_or_firmware")
        self.assertEqual(resolve_capability_state(
            connector_implemented=True, reachable=True, observed=False),
            "not_exposed")
        self.assertEqual(resolve_capability_state(
            connector_implemented=True, reachable=True, observed=True),
            "verified_available")
        self.assertEqual(resolve_capability_state(connector_implemented=True),
                         "not_tested")

    def test_profile_payload_does_not_claim_physical_device_validation(self):
        routeros = next(row for row in DEFAULT_REGISTRY.list() if row["id"] == "routeros")
        self.assertEqual(routeros["capability_status"]["identity"], "not_tested")
        hikvision = next(row for row in DEFAULT_REGISTRY.list() if row["id"] == "hikvision")
        self.assertEqual(hikvision["capability_status"]["identity-hints"],
                         "connector_not_implemented")

    def test_filter_by_category(self):
        rows = DEFAULT_REGISTRY.list(category="nvr")
        ids = {row["id"] for row in rows}
        self.assertTrue({"hikvision", "dahua", "onvif-discovery"} <= ids)

    def test_registry_rejects_duplicate_and_write_capable_adapter(self):
        registry = AdapterRegistry()
        spec = AdapterSpec("demo", "Demo", (), (), (), ())
        registry.register(spec)
        with self.assertRaises(ValueError):
            registry.register(spec)
        with self.assertRaises(ValueError):
            registry.register(AdapterSpec("unsafe", "Unsafe", (), (), (), (), mode="read_write"))

    def test_executor_requires_declared_credentials_and_returns_object(self):
        registry = AdapterRegistry()
        spec = AdapterSpec("test-api", "Test API", ("Example",), ("switch",),
                           ("https",), ("inventory",), implemented=True,
                           credential_fields=("username", "password"))
        registry.register(spec, lambda ctx: {"devices": [{"ip": ctx.target}]})
        with self.assertRaises(ValueError):
            registry.execute("test-api", AdapterContext("10.0.0.2", {"username": "operator"}))
        result = registry.execute("test-api", AdapterContext(
            "10.0.0.2", {"username": "operator", "password": "secret"}))
        self.assertEqual(result["devices"][0]["ip"], "10.0.0.2")

    def test_profile_cannot_be_executed_as_if_api_were_implemented(self):
        with self.assertRaises(RuntimeError):
            DEFAULT_REGISTRY.execute("hikvision", AdapterContext("10.0.0.3"))

    def test_normalization_preserves_missing_identity_as_missing(self):
        row = normalize_observation({"ip": "10.0.0.4", "confidence": 0.7},
                                    source="test-snmp")
        self.assertEqual(row["ip"], "10.0.0.4")
        self.assertEqual(row["identity_confidence"], 0.7)
        self.assertNotIn("vendor", row)
        self.assertEqual(row["source"], "test-snmp")


if __name__ == "__main__":
    unittest.main()

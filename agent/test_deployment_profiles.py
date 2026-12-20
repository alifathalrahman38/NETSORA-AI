import unittest

from deployment_profiles import validate_profile


class DeploymentProfileTests(unittest.TestCase):
    def test_school_profile_can_mix_departments_and_vendors(self):
        result = validate_profile({
            "id": "school-riyadh", "name": "School Riyadh",
            "networks": ["10.29.0.0/21", "192.168.20.0/24"],
            "adapters": ["routeros", "snmpv3", "onvif-discovery", "hikvision", "unifi"],
            "departments": [
                {"id": "admin", "name": "Administration", "vlan": 10},
                {"id": "boys", "name": "Boys", "vlan": 20},
                {"id": "girls", "name": "Girls", "vlan": 30},
            ],
        })
        self.assertEqual(result["networks"], ["10.29.0.0/21", "192.168.20.0/24"])
        self.assertEqual(len(result["departments"]), 3)
        self.assertFalse(result["credentials_stored"])

    def test_rejects_public_or_oversized_network(self):
        for cidr in ("8.8.8.0/24", "10.0.0.0/20"):
            with self.subTest(cidr=cidr), self.assertRaises(ValueError):
                validate_profile({"id": "company1", "name": "Company",
                                  "networks": [cidr], "adapters": []})

    def test_rejects_unknown_adapter_and_invalid_vlan(self):
        with self.assertRaises(ValueError):
            validate_profile({"id": "company1", "name": "Company",
                              "adapters": ["made-up-vendor"]})
        with self.assertRaises(ValueError):
            validate_profile({"id": "company1", "name": "Company",
                              "departments": [{"id": "admin", "name": "Admin", "vlan": 5000}]})

    def test_credentials_are_never_copied_into_profile(self):
        result = validate_profile({"id": "company1", "name": "Company",
                                   "username": "admin", "password": "not-stored"})
        self.assertNotIn("username", result)
        self.assertNotIn("password", result)
        self.assertFalse(result["credentials_stored"])


if __name__ == "__main__":
    unittest.main()

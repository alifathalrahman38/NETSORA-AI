import unittest
from vendor_registry import identify_vendor, classify_identity, CAMERA_VENDORS, WIFI_VENDORS


class VendorRegistryTests(unittest.TestCase):
    def test_network_and_security_vendors(self):
        self.assertEqual(identify_vendor("MikroTik RouterOS"), "MikroTik")
        self.assertEqual(identify_vendor("Cisco IOS XE"), "Cisco")
        self.assertEqual(identify_vendor("Fortinet FortiGate"), "Fortinet")
        self.assertEqual(identify_vendor("Ruckus SmartZone"), "Ruckus")
        self.assertEqual(identify_vendor("TP-Link Omada"), "TP-Link")

    def test_camera_vendors_are_recognized_without_inventing_exact_model(self):
        for vendor in ("Hikvision", "Dahua", "Axis", "Uniview", "Hanwha Vision",
                       "Vivotek", "Reolink", "Avigilon"):
            with self.subTest(vendor=vendor):
                result = classify_identity({"sysDescr": vendor + " network camera"})
                self.assertEqual(result["vendor"], vendor)
                self.assertEqual(result["device_type"], "كاميرا أو NVR محتمل")
                self.assertTrue(result["model"].startswith(vendor))

    def test_wifi_vendor_families_are_listed(self):
        for vendor in ("Ubiquiti", "Cisco", "Aruba", "TP-Link", "Ruijie",
                       "Ruckus", "Cambium", "Huawei", "Grandstream"):
            self.assertIn(vendor, WIFI_VENDORS)

    def test_unknown_vendor_is_not_guessed_from_opaque_oid(self):
        result = classify_identity({
            "sysDescr": "Generic embedded network device",
            "sysObjectID": "1.3.6.1.4.1.99999.1",
            "sysName": "switch-01",
        })
        self.assertEqual(result["vendor"], "")
        self.assertEqual(result["device_type"], "جهاز شبكة عبر SNMP؛ الشركة غير معروفة")


if __name__ == "__main__":
    unittest.main()



class VendorFingerprintSpecificityTests(unittest.TestCase):
    def test_specific_brands_win_over_parent_brand_terms(self):
        cases = {
            "Dell EMC PowerStore": "Dell EMC",
            "Cisco Meraki cloud-managed switch": "Cisco Meraki",
            "Huawei FusionCompute": "Huawei Fusion",
            "Hewlett Packard Enterprise ProLiant": "HPE",
        }
        for description, expected in cases.items():
            with self.subTest(description=description):
                self.assertEqual(identify_vendor(description), expected)

    def test_attendance_vendors_are_identified(self):
        for description, expected in (
            ("ZKTeco biometric attendance terminal", "ZKTeco"),
            ("Anviz access control terminal", "Anviz"),
            ("Suprema BioStation", "Suprema"),
        ):
            with self.subTest(description=description):
                self.assertEqual(identify_vendor(description), expected)

    def test_enterprise_and_peripheral_families_are_present(self):
        for description, expected in (
            ("Juniper Networks JunOS", "Juniper"),
            ("Fortinet FortiGate", "Fortinet"),
            ("Epson network printer", "Epson"),
            ("Vertiv Liebert UPS", "Vertiv"),
            ("Raspberry Pi OS", "Raspberry Pi"),
        ):
            with self.subTest(description=description):
                self.assertEqual(identify_vendor(description), expected)

    def test_unknown_model_is_not_invented(self):
        result = classify_identity({
            "sysDescr": "Generic Embedded Linux",
            "sysObjectID": "1.3.6.1.4.1.99999",
            "sysName": "edge-device-01",
        })
        self.assertEqual(result["vendor"], "")
        self.assertEqual(result["model"], "Generic Embedded Linux")
        self.assertEqual(result["confidence"], 0.48)

    def test_vendor_categories_include_camera_and_wifi_families(self):
        self.assertIn("Hikvision", CAMERA_VENDORS)
        self.assertIn("Ruckus", WIFI_VENDORS)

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

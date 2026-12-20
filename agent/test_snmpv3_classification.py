import unittest
from snmpv3 import classify_snmp_identity


class SNMPIdentityClassificationTests(unittest.TestCase):
    def test_mikrotik_is_detected_from_explicit_sysdescr(self):
        result = classify_snmp_identity({
            "sysName": "school-core",
            "sysDescr": "MikroTik RouterOS 7.16.2 RB3011UiAS",
            "sysObjectID": "1.3.6.1.4.1.14988"
        })
        self.assertEqual(result["vendor"], "MikroTik")
        self.assertEqual(result["device_type"], "راوتر أو سويتش أو نقطة وصول")
        self.assertIn("RB3011UiAS", result["model"])
        self.assertGreaterEqual(result["confidence"], 0.8)

    def test_camera_vendor_is_not_misreported_as_network_switch(self):
        result = classify_snmp_identity({
            "sysName": "recorder",
            "sysDescr": "Hikvision Network Video Recorder",
            "sysObjectID": ""
        })
        self.assertEqual(result["vendor"], "Hikvision")
        self.assertEqual(result["device_type"], "كاميرا أو NVR محتمل")

    def test_unknown_identity_does_not_invent_vendor_or_model(self):
        result = classify_snmp_identity({
            "sysName": "device-01", "sysDescr": "Embedded Linux",
            "sysObjectID": "1.3.6.1.4.1.99999"
        })
        self.assertEqual(result["vendor"], "")
        self.assertEqual(result["device_type"], "جهاز شبكة عبر SNMP؛ الشركة غير معروفة")
        self.assertLess(result["confidence"], 0.8)

    def test_opaque_enterprise_id_does_not_invent_vendor(self):
        result = classify_snmp_identity({
            "sysName": "access-01", "sysDescr": "Wireless access point",
            "sysObjectID": "1.3.6.1.4.1.41112.1."
        })
        self.assertEqual(result["vendor"], "")
        self.assertEqual(result["model"], "Wireless access point")

    def test_if_table_varbinds_are_grouped_into_readable_ports(self):
        from snmpv3 import parse_interface_varbinds
        rows = parse_interface_varbinds([
            ("1.3.6.1.2.1.2.2.1.1.3", "3"),
            ("1.3.6.1.2.1.2.2.1.2.3", "ether3"),
            ("1.3.6.1.2.1.2.2.1.5.3", "1000000000"),
            ("1.3.6.1.2.1.2.2.1.6.3", "00:11:22:33:44:55"),
            ("1.3.6.1.2.1.2.2.1.8.3", "1"),
            ("1.3.6.1.2.1.2.2.1.10.3", "12345"),
            ("1.3.6.1.2.1.2.2.1.16.3", "67890"),
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "ether3")
        self.assertEqual(rows[0]["speed"], "1000000000")
        self.assertEqual(rows[0]["mac"], "00:11:22:33:44:55")
        self.assertEqual(rows[0]["status"], "1")
        self.assertEqual(rows[0]["in_octets"], "12345")
        self.assertEqual(rows[0]["out_octets"], "67890")

    def test_if_table_parser_ignores_unrelated_oids(self):
        from snmpv3 import parse_interface_varbinds
        self.assertEqual(parse_interface_varbinds([
            ("1.3.6.1.2.1.1.5.0", "router-name"),
            ("1.3.6.1.2.1.2.2.1.2.bad", "invalid-index"),
        ]), [])

    def test_zkteco_is_reported_as_attendance_device_candidate(self):
        result = classify_snmp_identity({
            "sysName": "attendance-gate", "sysDescr": "ZKTeco biometric terminal",
            "sysObjectID": ""
        })
        self.assertEqual(result["vendor"], "ZKTeco")
        self.assertEqual(result["device_type"], "جهاز حضور/بصمة محتمل")


if __name__ == "__main__":
    unittest.main()

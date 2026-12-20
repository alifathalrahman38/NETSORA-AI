import unittest
from discovery_protocols import _extract_xml_identity, _ip_from_xaddrs, _private_ip


class MulticastDiscoveryParsingTests(unittest.TestCase):
    def test_onvif_probe_match_extracts_scopes_and_xaddrs(self):
        payload = b'''<Envelope xmlns:d="urn:schemas-xmlsoap-org:ws:2005:04:discovery">
          <ProbeMatch><Scopes>onvif://www.onvif.org/name/Camera-01</Scopes>
          <XAddrs>http://10.29.0.22/onvif/device_service</XAddrs></ProbeMatch>
        </Envelope>'''
        parsed = _extract_xml_identity(payload)
        self.assertIn("Camera-01", parsed["scopes"])
        self.assertEqual(_ip_from_xaddrs(parsed["xaddrs"]), "10.29.0.22")

    def test_non_private_or_invalid_targets_are_not_accepted(self):
        self.assertEqual(_private_ip("8.8.8.8"), "")
        self.assertEqual(_private_ip("127.0.0.1"), "")
        self.assertEqual(_private_ip("not-an-ip"), "")
        self.assertEqual(_private_ip("10.29.0.22"), "10.29.0.22")

    def test_malformed_xml_is_ignored(self):
        self.assertEqual(_extract_xml_identity(b"<bad"), {})


if __name__ == "__main__":
    unittest.main()

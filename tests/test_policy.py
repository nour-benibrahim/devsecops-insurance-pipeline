import unittest
from datetime import date
from scripts.trivy_gate import evaluate


class PolicyTests(unittest.TestCase):
    def test_policy(self):
        finding = dict(VulnerabilityID="CVE-2099-12345", PkgName="demo",
                       InstalledVersion="1", FixedVersion="2", Severity="CRITICAL")
        rule = dict(cve="CVE-2099-12345", package="demo", version="1", owner="Test team",
                    reason="Synthetic test only", expires="2030-01-02")

        def run(rules, **changes):
            return evaluate({"Results": [{"Vulnerabilities": [dict(finding, **changes)]}]},
                            rules, date(2030, 1, 1))

        self.assertTrue(run([])["blocked"])
        self.assertEqual(run([rule])["accepted"], [rule])
        self.assertFalse(run([rule])["blocked"])
        self.assertTrue(run([dict(rule, expires="2030-01-01")])["blocked"])
        self.assertTrue(run([dict(rule, expires="2029-12-31")])["blocked"])
        self.assertTrue(run([rule], InstalledVersion="3")["blocked"])
        self.assertTrue(run([rule], PkgName="other")["blocked"])
        self.assertFalse(run([], FixedVersion="")["blocked"])
        self.assertFalse(run([], Severity="HIGH")["blocked"])
        for invalid in ([rule, rule], [dict(rule, owner="")], [dict(rule, expires="bad")]):
            with self.assertRaises(ValueError):
                run(invalid)

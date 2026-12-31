"""Untrusted historic feed links use the scanner's credential-free URL boundary."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class SafeBrowserLinks(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_credentialed_and_ambiguous_authorities_are_rejected(self):
        self.check(r"""
            for(const bad of ["https://user:password@example.test/a","https://user@example.test/a","https://@example.test/a",
                "https://example.test%2f.evil.test/a","https://good.test\\@bad.test/a","https:\\example.test/a",
                "https://exa\nmple.test/a","https://example.test/a\u0000","https:///example.test/a",
                "https://example.test:99999/a","javascript:alert(1)","//example.test/path",42]) {
                assert.equal(safeUrl(bad),"",String(bad));
            }
            for(const good of ["https://example.test/@name?q=a%40b","https://example.test/a%5Cb",
                "http://example.test:8080/a","https://[2001:db8::1]:443/path","https://example.test/路径"]) {
                assert.ok(safeUrl(good),good);
            }
        """)

    def test_unsafe_url_does_not_gain_radar_or_catalog_evidence(self):
        self.check("""
            const r={id:"f",headline:"Model",sourceName:"Hugging Face: Trending GGUF",sourceUrl:"https://user@huggingface.co/a/model",summary:"Trending GGUF model on Hugging Face, license mit."};
            assert.equal(indexFindings([r]).size,0);
            assert.equal(hubModelEvidence(r),null);
            assert.doesNotMatch(storyTitle(r),/href=/);
            assert.doesNotMatch(wireTitle({url:r.sourceUrl,headline:r.headline}),/href=/);
        """)

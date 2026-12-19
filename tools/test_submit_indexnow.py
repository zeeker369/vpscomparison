import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import submit_indexnow as mod


class IndexNowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.url = mod.BASE + "/example/"
        self.xml = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    '<url><loc>' + self.url + '</loc></url></urlset>').encode()
        (self.root / "sitemap.xml").write_bytes(self.xml)
        (self.root / "example").mkdir()
        self.html = ('<html><head><link rel="canonical" href="' + self.url
                     + '"></head><body>Price</body></html>').encode()
        (self.root / "example/index.html").write_bytes(self.html)
        self.state = {"version": 1, "accepted": {}, "retry_after": 0}
        self.live = {mod.BASE + "/" + mod.KEY + ".txt": (200, mod.KEY.encode(), {}),
                     mod.BASE + "/sitemap.xml": (200, self.xml, {}),
                     self.url: (200, self.html, {})}
        self.calls = []

    def get(self, url):
        return self.live[url]

    def post(self, url, payload):
        self.calls.append(json.loads(payload))
        return 200, b"", {}

    def run_sync(self, dry=False, post=None):
        return mod.run(self.root, self.state, dry, self.get, post or self.post)

    def test_first_then_no_duplicate(self):
        self.assertEqual(self.run_sync()["ready"], [self.url])
        self.assertEqual(self.calls[0]["urlList"], [self.url])
        self.assertEqual(self.run_sync()["changed"], [])
        self.assertEqual(len(self.calls), 1)

    def test_dry_run_does_not_submit(self):
        self.assertEqual(self.run_sync(True)["ready"], [self.url])
        self.assertFalse(self.calls)
        self.assertFalse(self.state["accepted"])

    def test_unpublished_content_deferred(self):
        self.live[self.url] = (200, b"older", {})
        self.assertEqual(self.run_sync()["deferred"], [self.url])
        self.assertFalse(self.calls)

    def test_key_and_sitemap_gate(self):
        self.live[mod.BASE + "/sitemap.xml"] = (200, b"<bad/>", {})
        with self.assertRaises(ValueError):
            self.run_sync()
        self.assertFalse(self.calls)

    def test_retry_and_pending(self):
        def limit(url, payload):
            return 429, b"", {"Retry-After": "7200"}
        self.assertTrue(self.run_sync(post=limit)["errors"])
        self.assertFalse(self.state["accepted"])
        self.assertTrue(self.run_sync()["errors"])
        self.state["retry_after"] = 0
        self.run_sync(post=lambda u, p: (202, b"", {}))
        self.assertIn(self.url, self.state["accepted"])

    def test_deleted_only_if_live_confirmed(self):
        old = mod.BASE + "/old/"
        self.state["accepted"][old] = "a" * 64
        self.live[old] = (200, b"old", {})
        self.assertIn(old, self.run_sync()["deferred"])
        self.live[old] = (410, b"", {})
        self.assertIn(old, self.run_sync()["ready"])
        self.assertNotIn(old, self.state["accepted"])

    def test_data_only_change(self):
        with patch.dict(mod.DEPENDENCIES, {"/example/": ["/data.json"]}):
            dep = self.root / "data.json"
            dep.write_bytes(b"1")
            self.live[mod.BASE + "/data.json"] = (200, b"1", {})
            self.run_sync()
            dep.write_bytes(b"2")
            self.assertIn(self.url, self.run_sync()["deferred"])
            self.live[mod.BASE + "/data.json"] = (200, b"2", {})
            self.assertIn(self.url, self.run_sync()["ready"])

    def test_foreign_host(self):
        with self.assertRaises(ValueError):
            mod.page_path("https://example.org/example/")

    def test_canonical_mismatch(self):
        (self.root / "example/index.html").write_bytes(b"<html/>")
        with self.assertRaises(ValueError):
            self.run_sync()


if __name__ == "__main__":
    unittest.main()

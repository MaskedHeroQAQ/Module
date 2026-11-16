import unittest

from scripts.sync_bilibili import FALLBACKS, resolve_scripts


class BilibiliSyncTests(unittest.TestCase):
    def test_repairs_only_exact_unreachable_script_urls(self):
        (airborne, pinned_airborne), (protobuf, pinned_protobuf) = FALLBACKS.items()
        repaired = airborne + b"?fixed=1"
        candidate = b"\r\n".join([
            b"#!desc=" + airborne,
            b"[Script]",
            b"# script-path=" + protobuf,
            b"a=type=http-request,script-path=" + airborne,
            b"b=type=http-response,script-path=" + protobuf + b",engine=webview",
            b"c=type=http-request,script-path=" + repaired,
            b"[MITM]",
        ])
        missing = {airborne.decode(), protobuf.decode()}
        expected = candidate.replace(b"a=type=http-request,script-path=" + airborne,
                                     b"a=type=http-request,script-path=" + pinned_airborne)
        expected = expected.replace(b"b=type=http-response,script-path=" + protobuf,
                                    b"b=type=http-response,script-path=" + pinned_protobuf)
        self.assertEqual(resolve_scripts(candidate, lambda url: url not in missing), expected)
        self.assertEqual(resolve_scripts(candidate, lambda url: True), candidate)

    def test_rejects_unavailable_script_without_working_fallback(self):
        for url in (next(iter(FALLBACKS)), b"https://example.com/new-script.js"):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "HTTP 404"):
                resolve_scripts(b"[Script]\na=type=http-request,script-path=" + url, lambda url: False)

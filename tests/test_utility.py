import unittest
import urllib.error
from unittest.mock import patch

from letx.src.errors import CommandError, HttpStatusError, NetworkError
from letx.src.utility import (
    fetch_bytes,
    fetch_url,
    format_dependencies,
    parse_template,
)


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def read(self, amount=-1):
        if amount is None or amount < 0:
            return self.data
        return self.data[:amount]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class UtilityTests(unittest.TestCase):
    def test_format_dependencies_normal(self):
        deps = "git cmake pkg-config"
        result = format_dependencies(deps)
        self.assertIn("-) git", result)
        self.assertIn("-) cmake", result)
        self.assertIn("-) pkg-config", result)

    def test_format_dependencies_empty(self):
        self.assertEqual(format_dependencies(""), "N/A")
        self.assertEqual(format_dependencies("N/A"), "N/A")

    def test_parse_template(self):
        template_content = """\
pkgname=calamares
version=3.4.2
revision=3
build_style=cmake
depends="kconfig kcoreaddons"
license="GPL-3.0-or-later"
"""
        result = parse_template(template_content)
        self.assertEqual(result["revision"], "3")
        self.assertEqual(result["build_style"], "cmake")
        self.assertEqual(result["depends"], "kconfig kcoreaddons")
        self.assertEqual(result["license"], "GPL-3.0-or-later")
        self.assertEqual(result["hostmakedepends"], "N/A")

    def test_parse_template_multiline_quoted_values(self):
        template_content = (
            "pkgname=foo\n"
            "version=1.2\n"
            'depends="one\n two three"\n'
            "short_desc='A short\n description'\n"
        )
        result = parse_template(template_content)
        self.assertEqual(result["depends"], "one\n two three")
        self.assertEqual(result["short_desc"], "A short\n description")


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.sleep_patch = patch("letx.src.utility.time.sleep")
        self.sleep = self.sleep_patch.start()
        self.addCleanup(self.sleep_patch.stop)

    def test_fetch_bytes_retries_transient_http_errors(self):
        url = "https://example.test/data"
        errors = [
            urllib.error.HTTPError(url, 503, "busy", None, None),
            urllib.error.HTTPError(url, 429, "slow down", None, None),
            FakeResponse(b"ok"),
        ]
        for error in errors[:2]:
            self.addCleanup(error.close)
        with patch(
            "letx.src.utility.urllib.request.urlopen", side_effect=errors
        ) as urlopen:
            result = fetch_bytes(url, retries=2, backoff=0)
        self.assertEqual(result, b"ok")
        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual(self.sleep.call_count, 2)

    def test_fetch_bytes_does_not_retry_client_errors(self):
        url = "https://example.test/missing"
        error = urllib.error.HTTPError(url, 404, "Not Found", None, None)
        self.addCleanup(error.close)
        with patch(
            "letx.src.utility.urllib.request.urlopen", side_effect=[error]
        ) as urlopen:
            with self.assertRaises(HttpStatusError) as context:
                fetch_bytes(url, retries=2, backoff=0)
        self.assertEqual(context.exception.status, 404)
        self.assertEqual(context.exception.exit_code, 1)
        self.assertEqual(urlopen.call_count, 1)
        self.sleep.assert_not_called()

    def test_fetch_bytes_retries_network_errors_then_fails(self):
        url = "https://example.test/down"
        errors = [
            urllib.error.URLError("dns failure"),
            urllib.error.URLError("dns failure"),
            urllib.error.URLError("dns failure"),
        ]
        with patch(
            "letx.src.utility.urllib.request.urlopen", side_effect=errors
        ) as urlopen:
            with self.assertRaises(NetworkError) as context:
                fetch_bytes(url, retries=2, backoff=0)
        self.assertEqual(context.exception.exit_code, 1)
        self.assertEqual(urlopen.call_count, 3)

    def test_fetch_bytes_retries_timeouts(self):
        url = "https://example.test/slow"
        with patch(
            "letx.src.utility.urllib.request.urlopen",
            side_effect=[TimeoutError(), FakeResponse(b"late")],
        ) as urlopen:
            result = fetch_bytes(url, retries=1, backoff=0)
        self.assertEqual(result, b"late")
        self.assertEqual(urlopen.call_count, 2)

    def test_fetch_bytes_rejects_invalid_url_and_large_response(self):
        with patch("letx.src.utility.urllib.request.urlopen") as urlopen:
            for url in ("ftp://example.test/x", "https://user:pass@example.test"):
                with self.subTest(url=url):
                    with self.assertRaises(CommandError):
                        fetch_bytes(url)
        urlopen.assert_not_called()

        with patch(
            "letx.src.utility.urllib.request.urlopen",
            return_value=FakeResponse(b"12345"),
        ):
            with self.assertRaises(CommandError):
                fetch_bytes("https://example.test/large", max_bytes=4)

    def test_fetch_url_rejects_invalid_utf8(self):
        with patch(
            "letx.src.utility.fetch_bytes", return_value=b"\xff\xfe"
        ):
            with self.assertRaises(CommandError):
                fetch_url("https://example.test/binary")


if __name__ == "__main__":
    unittest.main()

"""Run: python tests/unit/google.py"""

import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import httpx

from script.backend.exceptions import GoogleAuthError, GoogleUnavailableError
from script.backend.oauth import google as google_module
from script.backend.oauth.module import GoogleOAuth

CLIENT_ID = "my-app.apps.googleusercontent.com"
GOOD = {
    "aud": CLIENT_ID, "iss": "https://accounts.google.com", "email_verified": "true",
    "email": "Ana@Gmail.com", "sub": "123", "name": "Ana", "picture": "https://lh3.googleusercontent.com/a/x=s96-c",
}
REAL_CLIENT = httpx.AsyncClient


def serve(handler):
    """Makes every httpx.AsyncClient of the module talk to `handler` instead of the network."""
    return patch.object(google_module.httpx, "AsyncClient", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))


def run(coro):
    return asyncio.run(coro)


class VerifyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.google = GoogleOAuth(CLIENT_ID)

    def verify(self, claims=None, status=200):
        with serve(lambda request: httpx.Response(status, json=claims if claims is not None else {})):
            return run(self.google.verify("t" * 30))

    def test_good_token_gives_the_identity_with_a_lowercase_email(self) -> None:
        identity = self.verify(GOOD)
        self.assertEqual((identity.email, identity.subject, identity.name), ("ana@gmail.com", "123", "Ana"))

    def test_token_for_another_app_is_refused(self) -> None:
        with self.assertRaises(GoogleAuthError):
            self.verify({**GOOD, "aud": "other-app"})

    def test_unverified_email_is_refused(self) -> None:
        with self.assertRaises(GoogleAuthError):
            self.verify({**GOOD, "email_verified": "false"})

    def test_wrong_issuer_is_refused(self) -> None:
        with self.assertRaises(GoogleAuthError):
            self.verify({**GOOD, "iss": "https://evil.example"})

    def test_token_google_rejects_is_refused(self) -> None:
        with self.assertRaises(GoogleAuthError):
            self.verify({"error": "invalid_token"}, status=400)

    def test_google_down_is_unavailable_not_a_bad_token(self) -> None:
        with self.assertRaises(GoogleUnavailableError):
            self.verify({}, status=500)

    def test_not_configured_is_unavailable(self) -> None:
        with self.assertRaises(GoogleUnavailableError):
            run(GoogleOAuth(None).verify("t" * 30))


class PhotoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.google = GoogleOAuth(CLIENT_ID)

    def photo(self, response: httpx.Response, url="https://lh3.googleusercontent.com/a/x=s96-c"):
        seen = []

        def handler(request):
            seen.append(str(request.url))
            return response

        with serve(handler):
            return run(self.google.download_photo(url)), seen

    def test_photo_becomes_a_data_url_and_asks_for_a_bigger_size(self) -> None:
        result, seen = self.photo(httpx.Response(200, content=b"\xff\xd8jpeg", headers={"content-type": "image/jpeg"}))
        self.assertTrue(result.startswith("data:image/jpeg;base64,"))
        self.assertTrue(seen[0].endswith("=s256-c"))

    def test_failures_give_none(self) -> None:
        self.assertIsNone(self.photo(httpx.Response(404))[0])
        self.assertIsNone(self.photo(httpx.Response(200, content=b"<html>", headers={"content-type": "text/html"}))[0])
        too_big = httpx.Response(200, content=b"x" * 300_000, headers={"content-type": "image/png"})
        self.assertIsNone(self.photo(too_big)[0])

    def test_no_photo_or_insecure_url_gives_none(self) -> None:
        self.assertIsNone(run(self.google.download_photo(None)))
        self.assertIsNone(run(self.google.download_photo("http://example.com/a.png")))


if __name__ == "__main__":
    unittest.main()

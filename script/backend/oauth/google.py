"""Checks Google sign-in tokens and downloads the Google profile photo."""

import base64
from dataclasses import dataclass

import httpx

from script.backend.exceptions import GoogleAuthError, GoogleUnavailableError
from script.backend.logs import logger

TOKEN_INFO_URL = "https://oauth2.googleapis.com/tokeninfo"
ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
PHOTO_MAX_BYTES = 250_000  # the base64 data URL must stay under the profile_image limit (400k)
PHOTO_SIZE = 256


@dataclass(frozen=True)
class GoogleIdentity:
    """Who Google says the person is."""

    subject: str
    email: str
    name: str
    picture: str | None


class GoogleOAuth:
    def __init__(self, client_id: str | None, timeout: float = 10.0) -> None:
        self.client_id = (client_id or "").strip() or None
        self.timeout = timeout
        if self.client_id is None:
            logger.warning("GOOGLE_CLIENT_ID not set; Google sign-in is disabled")

    async def verify(self, credential: str) -> GoogleIdentity:
        """Asks Google to check the ID token (signature and expiry) and then checks it was issued for this app."""
        if self.client_id is None:
            raise GoogleUnavailableError("Google sign-in is not configured")

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                answer = await client.get(TOKEN_INFO_URL, params={"id_token": credential})
        except httpx.HTTPError as error:
            logger.error(f"Google could not be reached ({type(error).__name__})")
            raise GoogleUnavailableError("Google is unavailable, try again later") from error

        if answer.status_code in (400, 401):
            logger.warning("Google refused the ID token")
            raise GoogleAuthError("Invalid Google credential")
        if answer.status_code != 200:
            logger.error(f"Google answered {answer.status_code} when checking the ID token")
            raise GoogleUnavailableError("Google is unavailable, try again later")

        claims = answer.json()
        # A token made for another app must never log anybody in here.
        if claims.get("aud") != self.client_id:
            logger.warning("A Google token for another app was refused")
            raise GoogleAuthError("Invalid Google credential")
        if claims.get("iss") not in ISSUERS:
            raise GoogleAuthError("Invalid Google credential")
        # An unverified email is the one thing that would let someone take over an existing account.
        if str(claims.get("email_verified")).lower() != "true":
            logger.warning("A Google account with an unverified email was refused")
            raise GoogleAuthError("Your Google email is not verified")

        email = str(claims.get("email") or "").strip().lower()
        subject = str(claims.get("sub") or "")
        if not email or not subject:
            raise GoogleAuthError("Invalid Google credential")

        return GoogleIdentity(
            subject=subject,
            email=email,
            name=str(claims.get("name") or "").strip() or email.split("@")[0],
            picture=claims.get("picture") or None,
        )

    async def download_photo(self, url: str | None) -> str | None:
        """The Google photo as a data URL (the format profile_image uses); None if it cannot be had."""
        if not url or not url.startswith("https://"):
            return None
        # Google photo URLs end in =s96-c; ask for a bigger one.
        if "=s" in url.rsplit("/", 1)[-1]:
            url = url.rsplit("=s", 1)[0] + f"=s{PHOTO_SIZE}-c"

        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                answer = await client.get(url)
        except httpx.HTTPError as error:
            logger.warning(f"The Google photo could not be downloaded ({type(error).__name__})")
            return None

        content_type = answer.headers.get("content-type", "").split(";")[0].strip().lower()
        if answer.status_code != 200 or not content_type.startswith("image/") or len(answer.content) > PHOTO_MAX_BYTES:
            logger.warning("The Google photo was not usable")
            return None
        return f"data:{content_type};base64,{base64.b64encode(answer.content).decode()}"

import logging
import re
import uuid
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.signing import TimestampSigner, BadSignature, SignatureExpired

logger = logging.getLogger(__name__)
User = get_user_model()
_onboarding_signer = TimestampSigner(salt='skillproof-oauth-onboarding')
ONBOARDING_MAX_AGE_SECONDS = 900  # 15 minutes


def create_onboarding_token(payload: dict) -> str:
    return _onboarding_signer.sign_object(payload)


def verify_onboarding_token(token: str) -> dict:
    try:
        return _onboarding_signer.unsign_object(token, max_age=ONBOARDING_MAX_AGE_SECONDS)
    except SignatureExpired:
        raise OAuthError("Onboarding session expired. Please sign in again.", status_code=400)
    except BadSignature:
        raise OAuthError("Invalid onboarding token.", status_code=400)

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"
GITHUB_EMAILS_URL = "https://api.github.com/user/emails"


class OAuthError(Exception):
    """Raised when an OAuth provider exchange or validation fails."""
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def is_allowed_redirect_uri(redirect_uri: str) -> bool:
    """Allow redirect URIs only on explicitly trusted frontend origins."""
    if not redirect_uri or not isinstance(redirect_uri, str):
        return False
    parsed = urlparse(redirect_uri)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    allowed = {o.rstrip("/") for o in getattr(settings, "CORS_ALLOWED_ORIGINS", [])}
    frontend_url = getattr(settings, "FRONTEND_URL", "")
    if frontend_url:
        fp = urlparse(frontend_url)
        if fp.scheme and fp.netloc:
            allowed.add(f"{fp.scheme}://{fp.netloc}".rstrip("/"))
    return origin in allowed


def generate_unique_username(seed: str) -> str:
    """Build a unique username containing only letters, numbers, and underscores."""
    cleaned = re.sub(r"[^\w]+", "_", (seed or "user").strip().lower()).strip("_")
    base = (cleaned or "user")[:24]
    candidate = base
    while User.objects.filter(username__iexact=candidate).exists():
        candidate = f"{base[:18]}_{uuid.uuid4().hex[:5]}"
    return candidate


def exchange_google_code(code: str, redirect_uri: str) -> dict:
    client_id = getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "")
    client_secret = getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        raise OAuthError("Google OAuth is not configured on the server.", status_code=503)

    if not is_allowed_redirect_uri(redirect_uri):
        raise OAuthError("Invalid redirect_uri.", status_code=400)

    try:
        token_resp = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
    except requests.RequestException:
        logger.exception("Google token exchange request failed")
        raise OAuthError("Could not reach Google authentication service.", status_code=502)

    if token_resp.status_code != 200:
        logger.warning("Google token exchange failed: %s", token_resp.status_code)
        raise OAuthError("Invalid or expired Google authorization code.", status_code=400)

    access_token = token_resp.json().get("access_token")
    if not access_token:
        raise OAuthError("Google did not return an access token.", status_code=400)

    try:
        profile_resp = requests.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
    except requests.RequestException:
        logger.exception("Google userinfo request failed")
        raise OAuthError("Could not fetch profile from Google.", status_code=502)

    if profile_resp.status_code != 200:
        raise OAuthError("Could not fetch profile from Google.", status_code=400)

    profile = profile_resp.json()
    email = (profile.get("email") or "").strip().lower()
    email_verified = bool(profile.get("email_verified"))
    if not email or not email_verified:
        raise OAuthError("Google account must have a verified email address.", status_code=400)

    return {
        "email": email,
        "full_name": (profile.get("name") or email.split("@")[0])[:255],
        "github_url": None,
    }


def exchange_github_code(code: str, redirect_uri: str) -> dict:
    client_id = getattr(settings, "GITHUB_OAUTH_CLIENT_ID", "")
    client_secret = getattr(settings, "GITHUB_OAUTH_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        raise OAuthError("GitHub OAuth is not configured on the server.", status_code=503)

    if not is_allowed_redirect_uri(redirect_uri):
        raise OAuthError("Invalid redirect_uri.", status_code=400)

    try:
        token_resp = requests.post(
            GITHUB_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
            headers={"Accept": "application/json"},
            timeout=10,
        )
    except requests.RequestException:
        logger.exception("GitHub token exchange request failed")
        raise OAuthError("Could not reach GitHub authentication service.", status_code=502)

    if token_resp.status_code != 200:
        logger.warning("GitHub token exchange failed: %s", token_resp.status_code)
        raise OAuthError("Invalid or expired GitHub authorization code.", status_code=400)

    token_data = token_resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise OAuthError("Invalid or expired GitHub authorization code.", status_code=400)

    gh_headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
    }

    try:
        profile_resp = requests.get(GITHUB_USER_URL, headers=gh_headers, timeout=10)
        emails_resp = requests.get(GITHUB_EMAILS_URL, headers=gh_headers, timeout=10)
    except requests.RequestException:
        logger.exception("GitHub profile/email fetch failed")
        raise OAuthError("Could not fetch profile from GitHub.", status_code=502)

    if profile_resp.status_code != 200:
        raise OAuthError("Could not fetch profile from GitHub.", status_code=400)

    profile = profile_resp.json()
    verified_email = None
    if emails_resp.status_code == 200 and isinstance(emails_resp.json(), list):
        emails = emails_resp.json()
        # Prefer primary verified email, fallback to any verified email
        primary = next((e for e in emails if e.get("primary") and e.get("verified") and e.get("email")), None)
        any_verified = next((e for e in emails if e.get("verified") and e.get("email")), None)
        chosen = primary or any_verified
        if chosen:
            verified_email = chosen["email"].strip().lower()

    if not verified_email:
        raise OAuthError("GitHub account must have at least one verified email address.", status_code=400)

    return {
        "email": verified_email,
        "full_name": (profile.get("name") or profile.get("login") or verified_email.split("@")[0])[:255],
        "github_url": profile.get("html_url") or None,
    }


def get_or_create_oauth_user(email: str, full_name: str, github_url: str | None = None):
    """
    Find existing user by verified lowercase email or create a new candidate account.
    Never allows OAuth to escalate or overwrite an existing user's role.
    """
    normalized_email = email.strip().lower()
    user = User.objects.filter(email__iexact=normalized_email).first()
    if user:
        if not user.is_active:
            raise OAuthError("This account has been deactivated.", status_code=403)
        if github_url and not user.github_url:
            user.github_url = github_url
            user.save(update_fields=["github_url"])
        return user, False

    username = generate_unique_username(normalized_email.split("@")[0])
    user = User(
        email=normalized_email,
        username=username,
        full_name=full_name or username,
        role="candidate",
        github_url=github_url,
    )
    user.set_unusable_password()
    user.save()
    return user, True

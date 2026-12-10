
"""
Gmail OAuth and API client for University Outreach Agent.

OAuth tokens are stored in the operating system credential vault through
the keyring package. The Google OAuth client file remains local.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import keyring
from google.auth.exceptions import RefreshError, GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


APP_NAME = "University Outreach Agent"
KEYRING_SERVICE = "UniversityOutreachAgent.Gmail"
KEYRING_USERNAME = "oauth_credentials"

# Use Google's canonical scope URI for the email identity permission.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
]

DEFAULT_CREDENTIAL_PATHS = (
    Path(__file__).resolve().parents[1] / "credentials.json",
    Path(__file__).resolve().parents[1] / "config" / "credentials.json",
)


class GmailConnectionError(RuntimeError):
    """Raised when Gmail OAuth or API access cannot be completed."""


class GmailClient:
    """Manage a single Gmail account connection for this desktop app."""

    def __init__(
        self,
        credentials_path: str | Path | None = None,
        service_name: str = KEYRING_SERVICE,
        username: str = KEYRING_USERNAME,
    ):
        self.credentials_path = (
            Path(credentials_path).expanduser()
            if credentials_path
            else self._find_credentials_file()
        )
        self.service_name = service_name
        self.username = username
        self._credentials: Credentials | None = None
        self._gmail_service = None
        self._connected_email: str | None = None

    @staticmethod
    def _find_credentials_file() -> Path:
        for candidate in DEFAULT_CREDENTIAL_PATHS:
            if candidate.is_file():
                return candidate
        return DEFAULT_CREDENTIAL_PATHS[0]

    @staticmethod
    def _ensure_secure_keyring() -> None:
        """Reject plaintext/fallback keyring backends."""
        backend = keyring.get_keyring()
        backend_name = (
            f"{backend.__class__.__module__}."
            f"{backend.__class__.__name__}"
        ).lower()

        allowed_markers = (
            "winvault",
            "windows",
            "keychain",
            "secretservice",
            "kwallet",
        )

        if not any(marker in backend_name for marker in allowed_markers):
            raise GmailConnectionError(
                "A secure operating-system credential vault is unavailable. "
                "Configure Windows Credential Manager support for Python "
                "keyring. OAuth tokens will not be stored in plaintext."
            )

    def _read_stored_credentials(self) -> Credentials | None:
        self._ensure_secure_keyring()

        stored = keyring.get_password(
            self.service_name,
            self.username,
        )

        if not stored:
            return None

        try:
            info = json.loads(stored)
            credentials = Credentials.from_authorized_user_info(
                info,
                scopes=SCOPES,
            )
        except Exception as error:
            raise GmailConnectionError(
                "The saved Gmail authorization data is invalid. "
                "Disconnect Gmail and connect the account again."
            ) from error

        return credentials

    def _store_credentials(self, credentials: Credentials) -> None:
        self._ensure_secure_keyring()

        keyring.set_password(
            self.service_name,
            self.username,
            credentials.to_json(),
        )

    def _delete_stored_credentials(self) -> None:
        self._ensure_secure_keyring()

        try:
            keyring.delete_password(
                self.service_name,
                self.username,
            )
        except keyring.errors.PasswordDeleteError:
            pass

    def connect(self) -> str:
        """Authorize Gmail and return the verified account email."""

        if not self.credentials_path.is_file():
            raise GmailConnectionError(
                "Google OAuth client file was not found.\n\n"
                f"Expected location:\n{self.credentials_path}\n\n"
                "Save the downloaded Desktop OAuth JSON as credentials.json."
            )

        self._ensure_secure_keyring()

        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(self.credentials_path),
                scopes=SCOPES,
            )

            credentials = flow.run_local_server(
                host="localhost",
                port=0,
                open_browser=True,
                authorization_prompt_message=(
                    "Authorize University Outreach Agent: {url}"
                ),
                success_message=(
                    "Gmail authorization completed. You may close this tab "
                    "and return to University Outreach Agent."
                ),
                access_type="offline",
                prompt="consent",
            )

            self._credentials = credentials
            self._gmail_service = None

            # Verify actual Gmail access before reporting success.
            email = self._fetch_profile_email()

            # Save only after successful API verification.
            self._store_credentials(credentials)

            self._connected_email = email
            return email

        except GmailConnectionError:
            raise
        except (
            OSError,
            ValueError,
            GoogleAuthError,
            HttpError,
        ) as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error
        except Exception as error:
            raise GmailConnectionError(
                f"Gmail authorization failed: {error}"
            ) from error

    def _load_credentials(self, refresh: bool = True) -> Credentials:
        if self._credentials is not None:
            credentials = self._credentials
        else:
            credentials = self._read_stored_credentials()

            if credentials is None:
                raise GmailConnectionError(
                    "No Gmail account is connected. Connect Gmail first."
                )

        if credentials.expired and credentials.refresh_token and refresh:
            try:
                credentials.refresh(Request())
                self._store_credentials(credentials)

            except RefreshError as error:
                self._clear_local_session()
                self._delete_stored_credentials()

                raise GmailConnectionError(
                    "Gmail authorization has expired or been revoked. "
                    "Connect the account again."
                ) from error

        if not credentials.valid:
            raise GmailConnectionError(
                "Gmail authorization is not valid. Connect the account again."
            )

        self._credentials = credentials
        return credentials

    def _get_service(self):
        if self._gmail_service is not None:
            return self._gmail_service

        credentials = self._load_credentials()

        try:
            self._gmail_service = build(
                "gmail",
                "v1",
                credentials=credentials,
                cache_discovery=False,
            )
        except Exception as error:
            raise GmailConnectionError(
                f"Could not initialize the Gmail API client: {error}"
            ) from error

        return self._gmail_service

    def _fetch_profile_email(self) -> str:
        try:
            self._get_service().users().drafts().list(
                userId="me",
                maxResults=1,
            ).execute()

            credentials = self._load_credentials()

            identity = build(
                "oauth2",
                "v2",
                credentials=credentials,
                cache_discovery=False,
            ).userinfo().get().execute()

            email = str(
                identity.get("email", "")
            ).strip().lower()

            if not email or identity.get("verified_email") is False:
                raise GmailConnectionError(
                    "Google did not return a verified account email address."
                )

            return email

        except GmailConnectionError:
            raise
        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

    def get_connection_status(self) -> dict[str, Any]:
        """Verify saved credentials against Gmail."""

        try:
            credentials = self._read_stored_credentials()

            if credentials is None:
                self._clear_local_session()

                return {
                    "connected": False,
                    "email": None,
                    "message": "Not connected",
                }

            self._credentials = credentials
            self._gmail_service = None

            email = self._fetch_profile_email()
            self._connected_email = email

            return {
                "connected": True,
                "email": email,
                "message": "Connected",
            }

        except GmailConnectionError as error:
            self._clear_local_session()

            return {
                "connected": False,
                "email": None,
                "message": str(error),
            }

    def get_profile(self) -> dict[str, Any]:
        try:
            credentials = self._load_credentials()

            return build(
                "oauth2",
                "v2",
                credentials=credentials,
                cache_discovery=False,
            ).userinfo().get().execute()

        except GmailConnectionError:
            raise
        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

    def disconnect(self) -> None:
        """Remove saved OAuth credentials from the OS credential vault."""
        self._delete_stored_credentials()
        self._clear_local_session()

    def _clear_local_session(self) -> None:
        self._credentials = None
        self._gmail_service = None
        self._connected_email = None

    @staticmethod
    def _format_google_error(error: Exception) -> str:
        if isinstance(error, HttpError):
            status = getattr(error.resp, "status", "unknown")

            try:
                payload = json.loads(error.content.decode("utf-8"))
                message = payload.get("error", {}).get("message")
            except Exception:
                message = None

            if status == 403:
                return (
                    "Google denied Gmail API access. Check that Gmail API "
                    "is enabled and the OAuth account has permission. "
                    + (message or "")
                ).strip()

            if status == 401:
                return (
                    "Google rejected the authorization. Reconnect Gmail. "
                    + (message or "")
                ).strip()

            return f"Gmail API error (HTTP {status}): {message or error}"

        return str(error)

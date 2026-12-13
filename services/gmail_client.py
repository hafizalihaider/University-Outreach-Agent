
"""
Gmail OAuth and API client for University Outreach Agent.

OAuth tokens are stored in the operating system credential vault through
the keyring package. Google OAuth client credentials are read locally
and are never copied into the application database.

Capabilities:
    - Authenticate a Gmail account.
    - Retrieve incoming messages.
    - Retrieve and manage Gmail drafts.
    - Create replies inside existing Gmail threads.
    - Verify required Gmail permissions.

This client does not automatically send emails.
"""

from __future__ import annotations

import base64
import json
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import keyring

from google.auth.exceptions import (
    RefreshError,
    GoogleAuthError,
)
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


APP_NAME = "University Outreach Agent"

KEYRING_SERVICE = "UniversityOutreachAgent.Gmail"
KEYRING_USERNAME = "oauth_credentials"

# Required permissions:
#
# gmail.readonly:
#   Read and list incoming Gmail messages.
#
# gmail.compose:
#   Create, retrieve, update, and delete drafts.
#
# openid + email:
#   Identify the authenticated Google account.
#
# No gmail.send permission is requested.

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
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
    """Manage Gmail authentication and API operations."""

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

    # ---------------------------------------------------------
    # Configuration and secure credential storage
    # ---------------------------------------------------------

    @staticmethod
    def _find_credentials_file() -> Path:
        for candidate in DEFAULT_CREDENTIAL_PATHS:
            if candidate.is_file():
                return candidate

        return DEFAULT_CREDENTIAL_PATHS[0]

    @staticmethod
    def _ensure_secure_keyring() -> None:
        """Reject plaintext or insecure keyring backends."""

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
                "keyring. OAuth tokens will not be stored in plaintext files."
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

            return credentials

        except Exception as error:
            raise GmailConnectionError(
                "Saved Gmail authorization data is invalid. "
                "Disconnect Gmail and authorize the account again."
            ) from error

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

    # ---------------------------------------------------------
    # OAuth authentication
    # ---------------------------------------------------------

    def connect(self) -> str:
        """
        Authenticate Gmail through Google's installed-app OAuth flow.

        Returns:
            Verified Gmail account email address.
        """

        if not self.credentials_path.is_file():
            raise GmailConnectionError(
                "Google OAuth client file was not found.\n\n"
                f"Expected location:\n{self.credentials_path}\n\n"
                "Download the OAuth Desktop application JSON from "
                "Google Cloud Console and save it as credentials.json."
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
                    "Gmail authorization completed. "
                    "You may close this tab and return to the application."
                ),
                access_type="offline",
                prompt="consent",
            )

            self._credentials = credentials
            self._gmail_service = None

            self._store_credentials(credentials)

            email = self._fetch_profile_email()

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

    # ---------------------------------------------------------
    # Credential management
    # ---------------------------------------------------------

    def _load_credentials(
        self,
        refresh: bool = True,
    ) -> Credentials:

        if self._credentials is not None:
            credentials = self._credentials

        else:
            credentials = self._read_stored_credentials()

            if credentials is None:
                raise GmailConnectionError(
                    "No Gmail account is connected. Connect Gmail first."
                )

        if (
            credentials.expired
            and credentials.refresh_token
            and refresh
        ):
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
                "Gmail authorization is not valid. "
                "Connect the account again."
            )

        self._credentials = credentials

        return credentials

    def _get_service(self):
        """Return an authenticated Gmail API service."""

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
                f"Could not initialize Gmail API client: {error}"
            ) from error

        return self._gmail_service

    # ---------------------------------------------------------
    # Account identity and connection verification
    # ---------------------------------------------------------

    def _fetch_profile_email(self) -> str:
        """
        Verify mailbox reading and draft access.

        Also retrieve the authenticated account email using OpenID.
        """

        try:
            service = self._get_service()

            # Verify incoming-message retrieval permission.
            service.users().messages().list(
                userId="me",
                maxResults=1,
            ).execute()

            # Verify draft retrieval permission.
            service.users().drafts().list(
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
                    "Google did not return a verified account email."
                )

            return email

        except GmailConnectionError:
            raise

        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

    def get_connection_status(self) -> dict[str, Any]:
        """
        Verify saved OAuth credentials against Gmail.

        A saved token alone does not mean the Gmail connection is healthy.
        """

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
        """Retrieve the authenticated Google account profile."""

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

    # ---------------------------------------------------------
    # Message retrieval
    # ---------------------------------------------------------

    def list_messages(
        self,
        query: str = "",
        max_results: int = 100,
        page_token: str | None = None,
    ) -> dict[str, Any]:
        """
        List Gmail messages matching a Gmail search query.

        This method requires gmail.readonly.
        """

        try:
            arguments = {
                "userId": "me",
                "maxResults": max(1, min(int(max_results), 500)),
            }

            if query:
                arguments["q"] = query

            if page_token:
                arguments["pageToken"] = page_token

            return (
                self._get_service()
                .users()
                .messages()
                .list(**arguments)
                .execute()
            )

        except GmailConnectionError:
            raise

        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

    def get_message(
        self,
        message_id: str,
        message_format: str = "full",
    ) -> dict[str, Any]:
        """Retrieve a Gmail message by its Gmail message ID."""

        if not message_id:
            raise ValueError("Gmail message ID is required.")

        try:
            return (
                self._get_service()
                .users()
                .messages()
                .get(
                    userId="me",
                    id=message_id,
                    format=message_format,
                )
                .execute()
            )

        except GmailConnectionError:
            raise

        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

    # ---------------------------------------------------------
    # Draft retrieval
    # ---------------------------------------------------------

    def list_drafts(
        self,
        max_results: int = 100,
        page_token: str | None = None,
    ) -> dict[str, Any]:

        try:
            arguments = {
                "userId": "me",
                "maxResults": max(1, min(int(max_results), 500)),
            }

            if page_token:
                arguments["pageToken"] = page_token

            return (
                self._get_service()
                .users()
                .drafts()
                .list(**arguments)
                .execute()
            )

        except GmailConnectionError:
            raise

        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

    def get_draft(
        self,
        draft_id: str,
        draft_format: str = "full",
    ) -> dict[str, Any]:

        if not draft_id:
            raise ValueError("Gmail draft ID is required.")

        try:
            return (
                self._get_service()
                .users()
                .drafts()
                .get(
                    userId="me",
                    id=draft_id,
                    format=draft_format,
                )
                .execute()
            )

        except GmailConnectionError:
            raise

        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

    # ---------------------------------------------------------
    # Reply draft creation
    # ---------------------------------------------------------

    def create_reply_draft(
        self,
        *,
        to: str,
        subject: str,
        body: str,
        thread_id: str,
        original_message_id: str,
        original_headers: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Create a Gmail draft inside an existing conversation.

        This method never sends an email.

        Gmail threading requires:
            - The original Gmail thread ID.
            - An In-Reply-To header.
            - A References header.
            - A matching reply subject.
        """

        to = str(to or "").strip()
        subject = str(subject or "").strip()
        body = str(body or "").strip()
        thread_id = str(thread_id or "").strip()
        original_message_id = str(
            original_message_id or ""
        ).strip()

        headers = (
            original_headers
            if isinstance(original_headers, dict)
            else {}
        )

        if not all(
            (
                to,
                subject,
                body,
                thread_id,
                original_message_id,
            )
        ):
            raise ValueError(
                "Recipient, subject, body, Gmail thread ID, "
                "and original message ID are required."
            )

        def header_value(
            source: dict[str, Any],
            name: str,
        ) -> str:

            for key, value in source.items():
                if str(key).lower() == name.lower():
                    return str(value or "").strip()

            return ""

        message_id_header = header_value(
            headers,
            "Message-ID",
        )

        references = header_value(
            headers,
            "References",
        )

        # Fetch the original RFC Message-ID when the local
        # message record does not contain it.
        if not message_id_header:

            try:
                metadata = (
                    self._get_service()
                    .users()
                    .messages()
                    .get(
                        userId="me",
                        id=original_message_id,
                        format="metadata",
                        metadataHeaders=[
                            "Message-ID",
                            "References",
                        ],
                    )
                    .execute()
                )

                fetched_headers = {
                    str(item.get("name", "")): str(
                        item.get("value", "")
                    )
                    for item in (
                        metadata.get("payload", {}).get("headers", [])
                    )
                    if isinstance(item, dict)
                }

                message_id_header = header_value(
                    fetched_headers,
                    "Message-ID",
                )

                references = (
                    references
                    or header_value(
                        fetched_headers,
                        "References",
                    )
                )

            except GmailConnectionError:
                raise

            except HttpError as error:
                raise GmailConnectionError(
                    self._format_google_error(error)
                ) from error

        if not message_id_header:
            raise GmailConnectionError(
                "Gmail did not provide the original Message-ID header. "
                "A safe threaded reply cannot be created."
            )

        reference_items = references.split()

        if message_id_header not in reference_items:
            reference_items.append(message_id_header)

        email_message = EmailMessage()

        email_message["To"] = to
        email_message["Subject"] = subject
        email_message["In-Reply-To"] = message_id_header

        if reference_items:
            email_message["References"] = " ".join(
                reference_items
            )

        email_message.set_content(body)

        raw = base64.urlsafe_b64encode(
            email_message.as_bytes()
        ).decode("ascii").rstrip("=")

        try:
            result = (
                self._get_service()
                .users()
                .drafts()
                .create(
                    userId="me",
                    body={
                        "message": {
                            "threadId": thread_id,
                            "raw": raw,
                        }
                    },
                )
                .execute()
            )

        except GmailConnectionError:
            raise

        except HttpError as error:
            raise GmailConnectionError(
                self._format_google_error(error)
            ) from error

        if not isinstance(result, dict) or not result.get("id"):
            raise GmailConnectionError(
                "Gmail did not confirm creation of the reply draft."
            )

        return result

    # ---------------------------------------------------------
    # Disconnect and cleanup
    # ---------------------------------------------------------

    def disconnect(self) -> None:
        """Remove the saved OAuth credentials from the OS vault."""

        self._delete_stored_credentials()
        self._clear_local_session()

    def _clear_local_session(self) -> None:
        self._credentials = None
        self._gmail_service = None
        self._connected_email = None

    # ---------------------------------------------------------
    # Google API error formatting
    # ---------------------------------------------------------

    @staticmethod
    def _format_google_error(error: Exception) -> str:

        if isinstance(error, HttpError):

            status = getattr(
                error.resp,
                "status",
                "unknown",
            )

            try:
                payload = json.loads(
                    error.content.decode("utf-8")
                )

                error_data = payload.get("error", {})
                message = error_data.get("message", "")
                reason = ""

                errors = error_data.get("errors", [])

                if errors:
                    reason = errors[0].get("reason", "")

            except Exception:
                message = str(error)
                reason = ""

            if status == 403:
                if reason == "insufficientPermissions":
                    return (
                        "Gmail authorization is missing required permissions. "
                        "Reconnect Gmail and grant the requested "
                        "gmail.readonly and gmail.compose permissions. "
                        f"Google response: {message}"
                    )

                return (
                    "Google denied Gmail API access. Check that Gmail API "
                    "is enabled in Google Cloud Console and that the OAuth "
                    f"account is permitted. Google response: {message}"
                )

            if status == 401:
                return (
                    "Google rejected the authorization. Reconnect Gmail. "
                    f"Google response: {message}"
                )

            if status == 429:
                return (
                    "Gmail API rate limit reached. Wait before retrying. "
                    f"Google response: {message}"
                )

            return (
                f"Gmail API error (HTTP {status}): {message or error}"
            )

        return str(error)

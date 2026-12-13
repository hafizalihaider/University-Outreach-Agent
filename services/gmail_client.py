
from __future__ import annotations

import os
import base64
import hmac
import json
import threading
import time
import webbrowser

from datetime import datetime, timezone
from email.header import decode_header, make_header
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import keyring

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.readonly",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
]

DEFAULT_CREDENTIAL_PATHS = (
    Path(__file__).resolve().parents[1] / "credentials.json",
    Path(__file__).resolve().parents[1] / "config" / "credentials.json",
)

OAUTH_TIMEOUT_SECONDS = 300
OAUTH_POLL_INTERVAL = 0.25


class GmailConnectionError(RuntimeError):
    pass


class QuietRequestHandler:
    """Suppress routine HTTP callback server output."""

    def __init__(self, *args, **kwargs):
        from wsgiref.simple_server import WSGIRequestHandler
        self._handler = WSGIRequestHandler(*args, **kwargs)


class GmailClient:

    def __init__(
        self,
        credentials_path: str | Path | None = None,
        service_name: str = "UniversityOutreachAgent.Gmail",
        username: str = "oauth_credentials",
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

        self._oauth_cancel_event = threading.Event()
        self._oauth_server = None

    @staticmethod
    def _find_credentials_file() -> Path:
        for candidate in DEFAULT_CREDENTIAL_PATHS:
            if candidate.is_file():
                return candidate

        return DEFAULT_CREDENTIAL_PATHS[0]

    # -----------------------------------------------------
    # KEYRING
    # -----------------------------------------------------

    def _ensure_secure_keyring(self):
        backend = keyring.get_keyring()

        backend_name = (
            f"{backend.__class__.__module__}."
            f"{backend.__class__.__name__}"
        ).lower()

        allowed = (
            "winvault",
            "windows",
            "keychain",
            "secretservice",
            "kwallet",
        )

        if not any(item in backend_name for item in allowed):
            raise GmailConnectionError(
                "Unsupported or insecure keyring backend: "
                f"{backend.__class__.__name__}. "
                "Configure Windows Credential Manager support."
            )

    def _read_stored_credentials(self):
        self._ensure_secure_keyring()

        stored = keyring.get_password(
            self.service_name,
            self.username,
        )

        if not stored:
            return None

        try:
            return Credentials.from_authorized_user_info(
                json.loads(stored),
                scopes=SCOPES,
            )
        except Exception as error:
            raise GmailConnectionError(
                f"Could not load saved OAuth credentials: "
                f"{type(error).__name__}: {error}"
            ) from error

    def _store_credentials(self, credentials):
        self._ensure_secure_keyring()

        keyring.set_password(
            self.service_name,
            self.username,
            credentials.to_json(),
        )

    def _delete_stored_credentials(self):
        self._ensure_secure_keyring()

        try:
            keyring.delete_password(
                self.service_name,
                self.username,
            )
        except keyring.errors.PasswordDeleteError:
            pass

    # -----------------------------------------------------
    # CANCELLATION
    # -----------------------------------------------------

    def cancel_connect(self):
        self._oauth_cancel_event.set()

    # -----------------------------------------------------
    # OAUTH CONNECTION
    # -----------------------------------------------------

    def connect(self) -> str:
        if not self.credentials_path.is_file():
            raise GmailConnectionError(
                "OAuth credentials file not found.\n"
                f"Expected: {self.credentials_path}"
            )

        self._ensure_secure_keyring()

        if self._oauth_server is not None:
            raise GmailConnectionError(
                "An OAuth authorization attempt is already running."
            )

        self._oauth_cancel_event.clear()

        server = None

        try:
            from wsgiref.simple_server import make_server, WSGIRequestHandler

            flow = InstalledAppFlow.from_client_secrets_file(
                str(self.credentials_path),
                scopes=SCOPES,
            )

            callback_result = []

            class SilentHandler(WSGIRequestHandler):
                def log_message(self, format, *args):
                    pass

            def oauth_callback(environ, start_response):
                query_string = environ.get("QUERY_STRING", "")
                query = parse_qs(query_string)

                returned_state = query.get("state", [""])[0]
                expected_state = flow.oauth2session._state

                if (
                    not returned_state
                    or not expected_state
                    or not hmac.compare_digest(
                        returned_state,
                        expected_state,
                    )
                ):
                    body = b"Invalid OAuth state. Return to the application."

                    start_response(
                        "400 Bad Request",
                        [
                            ("Content-Type", "text/plain"),
                            ("Content-Length", str(len(body))),
                        ],
                    )
                    return [body]

                if query.get("error"):
                    error = query.get(
                        "error_description",
                        query["error"],
                    )[0]

                    callback_result.append({"error": error})

                else:
                    callback_result.append({
                        "url": f"{flow.redirect_uri}?{query_string}"
                    })

                body = (
                    b"<html><body style='font-family:Arial;"
                    b"text-align:center;padding:40px'>"
                    b"<h2>Authorization response received.</h2>"
                    b"<p>Return to University Outreach Agent.</p>"
                    b"</body></html>"
                )

                start_response(
                    "200 OK",
                    [
                        ("Content-Type", "text/html; charset=utf-8"),
                        ("Content-Length", str(len(body))),
                    ],
                )

                return [body]

            server = make_server(
                "localhost",
                0,
                oauth_callback,
                handler_class=SilentHandler,
            )

            self._oauth_server = server
            server.timeout = OAUTH_POLL_INTERVAL

            flow.redirect_uri = (
                f"http://localhost:{server.server_port}/"
            )

            authorization_url, _ = flow.authorization_url(
                access_type="offline",
                prompt="consent",
            )

            print("\n[GMAIL] Opening Google authorization page.")

            browser_opened = webbrowser.open(
                authorization_url,
                new=1,
                autoraise=True,
            )

            if not browser_opened:
                raise GmailConnectionError(
                    "Python could not open the default browser. "
                    "Check your Windows default browser configuration."
                )

            deadline = time.monotonic() + OAUTH_TIMEOUT_SECONDS

            while not callback_result:
                if self._oauth_cancel_event.is_set():
                    raise GmailConnectionError(
                        "Authorization cancelled by user."
                    )

                if time.monotonic() >= deadline:
                    raise GmailConnectionError(
                        "Google authorization timed out."
                    )

                server.handle_request()

            if self._oauth_cancel_event.is_set():
                raise GmailConnectionError(
                    "Authorization cancelled by user."
                )

            if callback_result[0].get("error"):
                raise GmailConnectionError(
                    "Google rejected authorization: "
                    + callback_result[0]["error"]
                )

            print("[GMAIL] OAuth callback received.")
            print("[GMAIL] Exchanging authorization code.")

            previous_transport_setting = os.environ.get(
                "OAUTHLIB_INSECURE_TRANSPORT"
            )

            os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

            try:
                flow.fetch_token(
                    authorization_response=callback_result[0]["url"]
                )
            finally:
                if previous_transport_setting is None:
                    os.environ.pop(
                        "OAUTHLIB_INSECURE_TRANSPORT",
                        None,
                    )
                else:
                    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = (
                        previous_transport_setting
                    )

            credentials = flow.credentials

            if self._oauth_cancel_event.is_set():
                raise GmailConnectionError(
                    "Authorization cancelled by user."
                )

            self._credentials = credentials
            self._gmail_service = None

            print("[GMAIL] Verifying Gmail API access.")

            email = self._fetch_profile_email()

            if self._oauth_cancel_event.is_set():
                raise GmailConnectionError(
                    "Authorization cancelled by user."
                )

            print(f"[GMAIL] Gmail API verification succeeded: {email}")

            self._store_credentials(credentials)
            self._connected_email = email

            return email

        except GmailConnectionError:
            raise

        except Exception as error:
            raise GmailConnectionError(
                f"{type(error).__name__}: {error}"
            ) from error

        finally:
            if server is not None:
                try:
                    server.server_close()
                finally:
                    self._oauth_server = None

    # -----------------------------------------------------
    # CREDENTIALS AND API
    # -----------------------------------------------------

    def _load_credentials(self):
        credentials = (
            self._credentials
            if self._credentials is not None
            else self._read_stored_credentials()
        )

        if credentials is None:
            raise GmailConnectionError(
                "No saved Gmail authorization was found."
            )

        if credentials.expired and credentials.refresh_token:
            try:
                print("[GMAIL] Refreshing expired OAuth access token.")

                credentials.refresh(Request())

                self._store_credentials(credentials)

            except Exception as error:
                raise GmailConnectionError(
                    f"OAuth token refresh failed: "
                    f"{type(error).__name__}: {error}"
                ) from error

        if not credentials.valid:
            raise GmailConnectionError(
                "OAuth credentials are not valid. Reconnect Gmail."
            )

        self._credentials = credentials
        return credentials

    def _get_service(self):
        if self._gmail_service is not None:
            return self._gmail_service

        credentials = self._load_credentials()

        self._gmail_service = build(
            "gmail",
            "v1",
            credentials=credentials,
            cache_discovery=False,
        )

        return self._gmail_service

    def _fetch_profile_email(self) -> str:
        print("[GMAIL] Testing Drafts Emails API access.")

        try:
            self._get_service().users().drafts().list(
                userId="me",
                maxResults=1,
            ).execute()

            print("[GMAIL] Drafts API request succeeded.")

            credentials = self._load_credentials()

            print("[GMAIL] Checking Google account identity.")

            identity = build(
                "oauth2",
                "v2",
                credentials=credentials,
                cache_discovery=False,
            ).userinfo().get().execute()

            email = str(
                identity.get("email", "")
            ).strip().lower()

            if not email:
                raise GmailConnectionError(
                    "Google returned an empty account email."
                )

            if identity.get("verified_email") is False:
                raise GmailConnectionError(
                    "Google returned an unverified account email."
                )

            return email

        except GmailConnectionError:
            raise

        except Exception as error:
            raise GmailConnectionError(
                f"Gmail API verification failed: "
                f"{type(error).__name__}: {error}"
            ) from error

    def get_connection_status(self) -> dict[str, Any]:
        try:
            credentials = self._read_stored_credentials()

            if credentials is None:
                self._clear_local_session()

                return {
                    "connected": False,
                    "email": None,
                    "message": "No saved Gmail authorization was found.",
                }

            self._credentials = credentials
            self._gmail_service = None

            email = self._fetch_profile_email()
            self._connected_email = email

            return {
                "connected": True,
                "email": email,
                "message": "Gmail API verification succeeded.",
            }

        except Exception as error:
            self._clear_local_session()

            message = (
                f"{type(error).__name__}: {error}"
            )

            print("\n[GMAIL STATUS CHECK FAILED]")
            print(message)

            return {
                "connected": False,
                "email": None,
                "message": message,
            }

    def get_profile(self):
        credentials = self._load_credentials()

        return build(
            "oauth2",
            "v2",
            credentials=credentials,
            cache_discovery=False,
        ).userinfo().get().execute()

    def disconnect(self):
        self._delete_stored_credentials()
        self._clear_local_session()

    def _clear_local_session(self):
        self._credentials = None
        self._gmail_service = None
        self._connected_email = None

    # -----------------------------------------------------
    # DRAFT HELPERS
    # -----------------------------------------------------

    @staticmethod
    def _decode_header_value(value):
        if not value:
            return ""

        try:
            return str(make_header(decode_header(value)))
        except Exception:
            return value

    @staticmethod
    def _decode_body_data(data):
        if not data:
            return ""

        try:
            decoded = base64.urlsafe_b64decode(
                data + "=" * (-len(data) % 4)
            )

            return decoded.decode("utf-8", errors="replace")

        except Exception:
            return ""

    @classmethod
    def _extract_message_body(cls, payload):
        plain_parts = []
        html_parts = []

        mime_type = payload.get("mimeType", "")
        data = payload.get("body", {}).get("data")

        if data:
            decoded = cls._decode_body_data(data)

            if mime_type == "text/plain":
                plain_parts.append(decoded)
            elif mime_type == "text/html":
                html_parts.append(decoded)

        for part in payload.get("parts", []):
            plain, html = cls._extract_message_body(part)

            if plain:
                plain_parts.append(plain)

            if html:
                html_parts.append(html)

        return (
            "\n".join(plain_parts).strip(),
            "\n".join(html_parts).strip(),
        )

    @classmethod
    def _format_draft(cls, draft):
        message = draft.get("message", {})
        payload = message.get("payload", {})

        headers = {}

        for header in payload.get("headers", []):
            name = header.get("name", "").lower()

            headers[name] = cls._decode_header_value(
                header.get("value", "")
            )

        plain_body, html_body = cls._extract_message_body(payload)

        internal_date = message.get("internalDate")
        created_at = None

        if internal_date:
            try:
                created_at = datetime.fromtimestamp(
                    int(internal_date) / 1000,
                    tz=timezone.utc,
                ).isoformat()
            except (ValueError, TypeError, OSError):
                pass

        return {
            "id": draft.get("id"),
            "message_id": message.get("id"),
            "thread_id": message.get("threadId"),
            "to": headers.get("to", ""),
            "cc": headers.get("cc", ""),
            "bcc": headers.get("bcc", ""),
            "subject": headers.get("subject", "(No subject)"),
            "date": headers.get("date", ""),
            "created_at": created_at,
            "snippet": message.get("snippet", ""),
            "body": plain_body or html_body,
            "html_body": html_body,
        }

    # -----------------------------------------------------
    # LIST DRAFTS
    # -----------------------------------------------------

    def list_drafts(self, max_results=100, query=None):
        if not 1 <= max_results <= 500:
            raise ValueError("max_results must be between 1 and 500.")

        service = self._get_service()
        drafts = []
        page_token = None

        try:
            while len(drafts) < max_results:
                args = {
                    "userId": "me",
                    "maxResults": min(max_results - len(drafts), 500),
                }

                if query and query.strip():
                    args["q"] = query.strip()

                if page_token:
                    args["pageToken"] = page_token

                response = (
                    service.users()
                    .drafts()
                    .list(**args)
                    .execute()
                )

                for item in response.get("drafts", []):
                    draft_id = item.get("id")

                    if not draft_id:
                        continue

                    full = (
                        service.users()
                        .drafts()
                        .get(
                            userId="me",
                            id=draft_id,
                            format="full",
                        )
                        .execute()
                    )

                    drafts.append(self._format_draft(full))

                    if len(drafts) >= max_results:
                        break

                page_token = response.get("nextPageToken")

                if not page_token:
                    break

            return drafts

        except Exception as error:
            raise GmailConnectionError(
                f"Could not retrieve Drafts Emails: "
                f"{type(error).__name__}: {error}"
            ) from error

    def count_drafts(self) -> int:
        """Return the exact number of drafts stored in Gmail."""

        service = self._get_service()
        total = 0
        page_token = None

        try:
            while True:
                arguments = {
                    "userId": "me",
                    "maxResults": 500,
                }

                if page_token:
                    arguments["pageToken"] = page_token

                response = (
                    service.users()
                    .drafts()
                    .list(**arguments)
                    .execute()
                )

                total += len(response.get("drafts", []))
                page_token = response.get("nextPageToken")

                if not page_token:
                    return total

        except Exception as error:
            raise GmailConnectionError(
                f"Could not count Drafts Emails: "
                f"{type(error).__name__}: {error}"
            ) from error

    def get_draft(self, draft_id):
        if not draft_id:
            raise ValueError("A Gmail draft ID is required.")

        try:
            response = (
                self._get_service()
                .users()
                .drafts()
                .get(
                    userId="me",
                    id=draft_id,
                    format="full",
                )
                .execute()
            )

            return self._format_draft(response)

        except Exception as error:
            raise GmailConnectionError(
                f"Could not retrieve Gmail draft: "
                f"{type(error).__name__}: {error}"
            ) from error

    # -----------------------------------------------------
    # CREATE DRAFT
    # -----------------------------------------------------

    def create_draft(
        self,
        to,
        subject,
        body,
        cc="",
        bcc="",
        thread_id=None,
        headers=None,
    ):
        if not to or not to.strip():
            raise ValueError("A recipient email address is required.")

        message = EmailMessage()
        message["To"] = to.strip()

        if cc and cc.strip():
            message["Cc"] = cc.strip()

        if bcc and bcc.strip():
            message["Bcc"] = bcc.strip()

        message["Subject"] = subject or ""

        # Only permit the RFC headers required for threading a reply.
        allowed_reply_headers = {
            "in-reply-to",
            "references",
        }

        if headers is not None:
            if not isinstance(headers, dict):
                raise TypeError("headers must be a dictionary.")

            for name, value in headers.items():
                normalized_name = str(name).strip().casefold()
                header_value = str(value or "").strip()

                if normalized_name not in allowed_reply_headers:
                    continue

                if not header_value:
                    continue

                if "\r" in header_value or "\n" in header_value:
                    raise ValueError(
                        f"Invalid newline in email header: {name}"
                    )

                canonical_name = (
                    "In-Reply-To"
                    if normalized_name == "in-reply-to"
                    else "References"
                )

                message[canonical_name] = header_value

        message.set_content(body or "")

        raw = base64.urlsafe_b64encode(
            message.as_bytes()
        ).decode("utf-8")

        request_body = {
            "message": {
                "raw": raw,
            }
        }

        if thread_id:
            request_body["message"]["threadId"] = thread_id

        try:
            response = (
                self._get_service()
                .users()
                .drafts()
                .create(
                    userId="me",
                    body=request_body,
                )
                .execute()
            )

            return self.get_draft(response["id"])

        except Exception as error:
            raise GmailConnectionError(
                f"Could not create Gmail draft: "
                f"{type(error).__name__}: {error}"
            ) from error
    # -----------------------------------------------------
    # DELETE DRAFT
    # -----------------------------------------------------

    def delete_draft(self, draft_id):
        if not draft_id:
            raise ValueError("A Gmail draft ID is required.")

        try:
            (
                self._get_service()
                .users()
                .drafts()
                .delete(
                    userId="me",
                    id=draft_id,
                )
                .execute()
            )

            return True

        except Exception as error:
            raise GmailConnectionError(
                f"Could not delete Gmail draft: "
                f"{type(error).__name__}: {error}"
            ) from error

    # -----------------------------------------------------
    # SEND DRAFT
    # -----------------------------------------------------

    def send_draft(self, draft_id):
        """
        Send an existing Gmail draft using its original draft ID.

        Gmail removes the draft after a successful send and returns
        the sent message resource.
        """
        if not draft_id or not str(draft_id).strip():
            raise ValueError("A Gmail draft ID is required.")

        try:
            response = (
                self._get_service()
                .users()
                .drafts()
                .send(
                    userId="me",
                    body={"id": draft_id},
                )
                .execute()
            )

            if not response or not response.get("id"):
                raise GmailConnectionError(
                    "Gmail did not return a valid sent message ID."
                )

            return {
                "success": True,
                "draft_id": draft_id,
                "message_id": response.get("id"),
                "thread_id": response.get("threadId"),
            }

        except GmailConnectionError:
            raise

        except Exception as error:
            raise GmailConnectionError(
                f"Could not send Gmail draft: "
                f"{type(error).__name__}: {error}"
            ) from error
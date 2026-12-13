
"""Retrieve only Gmail messages involving saved university email addresses.

Gmail search is used only for candidate retrieval. Message direction is
verified using Gmail labels and the authoritative drafts.get() resource.
Exact email headers are checked before any message is returned.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from email.header import decode_header, make_header
from html.parser import HTMLParser
from typing import Any, Iterable

from services.university_email_filter import (
    active_university_index,
    match_message_to_universities,
    normalize_email,
)


class UniversityGmailSyncError(RuntimeError):
    """Raised when Gmail retrieval fails or returns an unusable response."""


class _HTMLTextExtractor(HTMLParser):

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        value = data.strip()
        if value:
            self.parts.append(value)

    def text(self) -> str:
        return " ".join(self.parts)


def _decode_header(value: str | None) -> str:
    if not value:
        return ""

    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return str(value)


def _decode_body_part(data: str | None) -> str:
    if not data:
        return ""

    try:
        raw = base64.urlsafe_b64decode(
            data + "=" * (-len(data) % 4)
        )
        return raw.decode("utf-8", errors="replace")
    except (ValueError, TypeError):
        return ""


def _extract_body(
    payload: dict[str, Any],
) -> tuple[str, str]:

    plain_parts: list[str] = []
    html_parts: list[str] = []

    mime_type = str(payload.get("mimeType", "")).lower()
    data = payload.get("body", {}).get("data")

    if data:
        decoded = _decode_body_part(data)

        if mime_type == "text/plain":
            plain_parts.append(decoded)
        elif mime_type == "text/html":
            html_parts.append(decoded)

    for part in payload.get("parts", []) or []:
        if isinstance(part, dict):
            plain, html = _extract_body(part)

            if plain:
                plain_parts.append(plain)

            if html:
                html_parts.append(html)

    return (
        "\n".join(plain_parts).strip(),
        "\n".join(html_parts).strip(),
    )


def _html_to_text(value: str) -> str:
    parser = _HTMLTextExtractor()

    try:
        parser.feed(value)
        parser.close()
        return parser.text()
    except Exception:
        return value


def _message_headers(
    payload: dict[str, Any],
) -> dict[str, str]:

    result: dict[str, list[str]] = {}

    for item in payload.get("headers", []) or []:
        if not isinstance(item, dict):
            continue

        name = str(
            item.get("name", "")
        ).strip().lower()

        value = _decode_header(
            item.get("value", "")
        )

        if name:
            result.setdefault(name, []).append(value)

    return {
        name: ", ".join(values)
        for name, values in result.items()
    }


def _timestamp(internal_date: Any) -> str | None:
    if internal_date in (None, ""):
        return None

    try:
        return datetime.fromtimestamp(
            int(internal_date) / 1000,
            tz=timezone.utc,
        ).isoformat()

    except (
        ValueError,
        TypeError,
        OSError,
        OverflowError,
    ):
        return None


def _format_message(
    message: dict[str, Any],
    direction: str,
    *,
    draft_id: str | None = None,
) -> dict[str, Any]:

    payload = message.get("payload") or {}
    headers = _message_headers(payload)

    plain_body, html_body = _extract_body(payload)

    return {
        "gmail_message_id": str(
            message.get("id") or ""
        ),
        "gmail_thread_id": str(
            message.get("threadId") or ""
        ),
        "gmail_draft_id": draft_id,
        "direction": direction,
        "from": headers.get("from", ""),
        "to": headers.get("to", ""),
        "cc": headers.get("cc", ""),
        "bcc": headers.get("bcc", ""),
        "subject": headers.get(
            "subject",
            "(No subject)",
        ),
        "date_header": headers.get("date", ""),
        "internal_date": _timestamp(
            message.get("internalDate")
        ),
        "snippet": str(
            message.get("snippet") or ""
        ),
        "body": (
            plain_body
            or _html_to_text(html_body)
        ),
        "html_body": html_body,
        "headers": headers,
        "label_ids": list(
            message.get("labelIds") or []
        ),
    }


def _gmail_labels(
    message: dict[str, Any],
) -> set[str]:
    """Return normalized Gmail system labels."""

    return {
        str(label).strip().upper()
        for label in message.get("labelIds", []) or []
        if label
    }


def _active_rows(
    rows: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:

    active = []

    for row in rows:
        if not isinstance(row, dict):
            continue

        if row.get("archived_at"):
            continue

        address = normalize_email(
            row.get("email")
        )

        if address and "@" in address:
            active.append(
                dict(row, email=address)
            )

    return active


def _list_messages(
    collection: Any,
    *,
    user_id: str,
    query: str,
    max_results: int,
) -> list[dict[str, str]]:
    """Paginate Gmail messages.list."""

    found: list[dict[str, str]] = []
    page_token = None

    while len(found) < max_results:

        arguments: dict[str, Any] = {
            "userId": user_id,
            "maxResults": min(
                500,
                max_results - len(found),
            ),
            "q": query,
        }

        if page_token:
            arguments["pageToken"] = page_token

        response = (
            collection.list(**arguments).execute()
        )

        for item in response.get("messages", []) or []:
            item_id = item.get("id")

            if item_id:
                found.append({
                    "id": str(item_id)
                })

        page_token = response.get("nextPageToken")

        if not page_token:
            break

    return found


def retrieve_university_messages(
    gmail_service: Any,
    university_rows: Iterable[dict[str, Any]],
    *,
    max_results_per_query: int = 500,
    user_id: str = "me",
) -> list[dict[str, Any]]:
    """Retrieve exact-matched incoming, sent and draft messages.

    Incoming messages must not have SENT or DRAFT labels.
    Sent messages must have the SENT label.
    Draft resources are identified by drafts.get(), not by requiring
    labelIds inside the embedded message.

    Exact saved-address matching is always performed locally.
    """

    if (
        isinstance(max_results_per_query, bool)
        or not isinstance(max_results_per_query, int)
        or max_results_per_query < 1
    ):
        raise ValueError(
            "max_results_per_query must be a positive integer."
        )

    rows = _active_rows(university_rows)

    if not rows:
        return []

    university_index = active_university_index(rows)
    addresses = sorted(university_index)

    if not addresses:
        return []

    messages_api = gmail_service.users().messages()
    drafts_api = gmail_service.users().drafts()

    candidate_ids = {
        "incoming": {},
        "sent": {},
        "draft": {},
    }

    # -----------------------------------------------------
    # CANDIDATE RETRIEVAL
    # -----------------------------------------------------

    for address in addresses:

        incoming_query = (
            f"from:{address} -in:sent -in:drafts"
        )

        sent_query = (
            f"in:sent "
            f"{{to:{address} cc:{address} bcc:{address}}}"
        )

        draft_query = (
            f"in:drafts "
            f"{{to:{address} cc:{address} bcc:{address}}}"
        )

        try:

            for item in _list_messages(
                messages_api,
                user_id=user_id,
                query=incoming_query,
                max_results=max_results_per_query,
            ):
                candidate_ids["incoming"][
                    item["id"]
                ] = item

            for item in _list_messages(
                messages_api,
                user_id=user_id,
                query=sent_query,
                max_results=max_results_per_query,
            ):
                candidate_ids["sent"][
                    item["id"]
                ] = item

            page_token = None
            fetched = 0

            while fetched < max_results_per_query:

                arguments: dict[str, Any] = {
                    "userId": user_id,
                    "maxResults": min(
                        500,
                        max_results_per_query - fetched,
                    ),
                    "q": draft_query,
                }

                if page_token:
                    arguments["pageToken"] = page_token

                response = (
                    drafts_api.list(
                        **arguments
                    ).execute()
                )

                for item in response.get("drafts", []) or []:

                    draft_id = item.get("id")

                    if draft_id:
                        candidate_ids["draft"][
                            str(draft_id)
                        ] = {
                            "id": str(draft_id)
                        }

                        fetched += 1

                        if fetched >= max_results_per_query:
                            break

                page_token = response.get("nextPageToken")

                if (
                    not page_token
                    or fetched >= max_results_per_query
                ):
                    break

        except Exception as error:

            raise UniversityGmailSyncError(
                f"Gmail candidate retrieval failed for {address}: "
                f"{type(error).__name__}: {error}"
            ) from error

    # -----------------------------------------------------
    # FULL MESSAGE VERIFICATION
    # -----------------------------------------------------

    verified_by_id: dict[str, dict[str, Any]] = {}

    # Incoming candidates.
    for item_id in candidate_ids["incoming"]:

        try:

            full = (
                messages_api.get(
                    userId=user_id,
                    id=item_id,
                    format="full",
                ).execute()
            )

            # IMPORTANT: initialize labels before inspecting them.
            labels = _gmail_labels(full)

            # A sent or draft message cannot be incoming.
            if "DRAFT" in labels or "SENT" in labels:
                continue

            formatted = _format_message(
                full,
                "incoming",
            )

            matches = match_message_to_universities(
                formatted["headers"],
                university_index,
                "incoming",
            )

            if matches:
                formatted["matched_universities"] = matches

                message_id = formatted["gmail_message_id"]

                if message_id:
                    verified_by_id[message_id] = formatted

        except Exception as error:

            raise UniversityGmailSyncError(
                f"Could not verify Gmail incoming candidate "
                f"{item_id}: {type(error).__name__}: {error}"
            ) from error

    # Sent candidates.
    for item_id in candidate_ids["sent"]:

        try:

            full = (
                messages_api.get(
                    userId=user_id,
                    id=item_id,
                    format="full",
                ).execute()
            )

            labels = _gmail_labels(full)

            if "DRAFT" in labels:
                continue

            if "SENT" not in labels:
                continue

            formatted = _format_message(
                full,
                "sent",
            )

            matches = match_message_to_universities(
                formatted["headers"],
                university_index,
                "sent",
            )

            if matches:
                formatted["matched_universities"] = matches

                message_id = formatted["gmail_message_id"]

                if message_id:
                    verified_by_id[message_id] = formatted

        except Exception as error:

            raise UniversityGmailSyncError(
                f"Could not verify Gmail sent candidate "
                f"{item_id}: {type(error).__name__}: {error}"
            ) from error

    # Draft candidates.
    for draft_id in candidate_ids["draft"]:

        try:

            full_draft = (
                drafts_api.get(
                    userId=user_id,
                    id=draft_id,
                    format="full",
                ).execute()
            )

            # drafts.get() identifies this as a draft resource.
            # labelIds in the embedded message are optional.
            message = full_draft.get("message") or {}

            if not message:
                continue

            # Preserve labels from the embedded message. If absent,
            # use labels from the outer resource if supplied.
            if not message.get("labelIds") and full_draft.get("labelIds"):
                message = dict(message)
                message["labelIds"] = full_draft["labelIds"]

            formatted = _format_message(
                message,
                "draft",
                draft_id=draft_id,
            )

            matches = match_message_to_universities(
                formatted["headers"],
                university_index,
                "draft",
            )

            if matches:
                formatted["matched_universities"] = matches

                message_id = formatted["gmail_message_id"]

                if message_id:
                    # Draft resource is authoritative if this message
                    # appeared in another candidate collection.
                    verified_by_id[message_id] = formatted

        except Exception as error:

            raise UniversityGmailSyncError(
                f"Could not verify Gmail draft "
                f"{draft_id}: {type(error).__name__}: {error}"
            ) from error

    verified = list(verified_by_id.values())

    verified.sort(
        key=lambda item: (
            item.get("internal_date") or "",
            item.get("gmail_message_id") or "",
        ),
        reverse=True,
    )

    return verified

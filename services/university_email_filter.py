
"""Exact-address filtering and AI classification for university Gmail messages.

Only messages exchanged with exact email addresses in the active university
directory are eligible for processing.
"""

from __future__ import annotations

import json
import math
from email.utils import getaddresses
from typing import Any, Iterable


CLASSIFICATION_CATEGORIES = (
    "Acceptance",
    "Rejection",
    "Waiting List",
    "Acknowledgement",
    "Information Requested",
    "Eligibility",
    "Funding",
    "Program Information",
    "Follow-up Required",
    "Other",
    "Unclear",
)


def normalize_email(value: str | None) -> str:
    """Normalize an address for exact comparison."""
    return str(value or "").strip().strip("<>").strip().lower()


def extract_addresses(*header_values: str | None) -> set[str]:
    """Extract mailbox addresses from RFC-style email headers."""
    combined = ", ".join(
        str(value).strip()
        for value in header_values
        if value and str(value).strip()
    )

    parsed = getaddresses([combined]) if combined else []

    return {
        address
        for _display_name, raw_address in parsed
        if (address := normalize_email(raw_address)) and "@" in address
    }


def active_university_index(
    rows: Iterable[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Build an exact email-address-to-university index."""
    index: dict[str, dict[str, Any]] = {}

    for row in rows:
        address = normalize_email(row.get("email"))

        if address:
            index[address] = dict(row)

    return index


def match_message_to_universities(
    headers: dict[str, str],
    university_index: dict[str, dict[str, Any]],
    direction: str,
) -> list[dict[str, Any]]:
    """Match incoming, sent, and draft messages to active universities."""
    direction = str(direction or "").strip().lower()

    if direction == "incoming":
        candidates = extract_addresses(headers.get("from", ""))

    elif direction in {"sent", "draft"}:
        candidates = extract_addresses(
            headers.get("to", ""),
            headers.get("cc", ""),
            headers.get("bcc", ""),
        )

    else:
        raise ValueError(
            "direction must be 'incoming', 'sent', or 'draft'."
        )

    return [
        university_index[address]
        for address in sorted(candidates & university_index.keys())
    ]


def gmail_queries_for_address(address: str) -> dict[str, str]:
    """Build Gmail search queries for candidate retrieval."""
    address = normalize_email(address)

    if not address or "@" not in address:
        raise ValueError("A valid university email address is required.")

    return {
        "incoming": f"from:{address}",
        "sent": f"in:sent {{to:{address} cc:{address} bcc:{address}}}",
        "draft": f"{{to:{address} cc:{address} bcc:{address}}}",
    }


def _unclear_result(rationale: str) -> dict[str, Any]:
    """Return a safe fallback when classification cannot be trusted."""
    return {
        "category": "Unclear",
        "confidence": 0.0,
        "rationale": rationale,
    }


def classify_incoming_message(
    ollama_client,
    subject: str,
    body: str,
) -> dict[str, Any]:
    """Classify an incoming university email using the configured Ollama model.

    This function does not change university application statuses.
    """

    prompt = f"""Classify this university email using exactly ONE category
from the following list:

{', '.join(CLASSIFICATION_CATEGORIES)}

CLASSIFICATION RULES:

1. Acceptance:
   Explicit admission, selection, or approval of the applicant.

2. Rejection:
   Explicit rejection or denial of the applicant or application.

3. Waiting List:
   The university explicitly states that the applicant has been placed
   on a waiting list, waitlist, or reserve list.
   Do not use this category merely because the application is pending,
   under review, or awaiting a decision.

4. Acknowledgement:
   Receipt confirmation, autoresponder, or confirmation that an email
   or application has been received.
   Acknowledgement is NEVER Acceptance.

5. Information Requested:
   The university asks the applicant to provide documents, details,
   forms, or additional information.

6. Eligibility:
   The email explains eligibility requirements or evaluates whether
   the applicant meets them.

7. Funding:
   Scholarships, grants, financial aid, stipends, or funding details.

8. Program Information:
   Exchange program details, courses, dates, curriculum, or structure.

9. Follow-up Required:
   The university explicitly requests a response or action, or the
   correspondence clearly requires follow-up.

10. Other:
    Relevant university correspondence that does not fit another category.

11. Unclear:
    Insufficient information to make a reliable classification.

IMPORTANT:
- Never infer acceptance from polite or encouraging language.
- Never infer rejection from delays or pending decisions.
- A waiting list requires an explicit waiting-list decision.
- If multiple categories appear relevant, select the primary purpose
  of the email.
- Be conservative. Choose Unclear when evidence is insufficient.
- Do not modify or recommend changes to the university's application status.

Return ONLY valid JSON in this format:

{{
    "category": "one category from the list",
    "confidence": 0.0,
    "rationale": "One concise sentence explaining the classification."
}}

Subject:
{str(subject or "")[:500]}

Email body:
{str(body or "")[:9000]}
"""

    response = ollama_client._request(
        "/api/chat",
        {
            "model": ollama_client.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a conservative university email "
                        "classification engine. Do not explain your "
                        "reasoning. Return only the requested JSON object."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            "stream": False,
            "format": "json",
            # Qwen3.5 can spend its generation budget on thinking.
            # Disable thinking so the response contains the classification.
            "think": False,
            "options": {
                "temperature": 0,
                "num_predict": 256,
            },
        },
    )

    if not isinstance(response, dict):
        return _unclear_result(
            "Ollama returned an invalid response structure."
        )

    message = response.get("message")

    if not isinstance(message, dict):
        return _unclear_result(
            "Ollama did not return a valid message object."
        )

    content = message.get("content")

    if not isinstance(content, str) or not content.strip():
        done_reason = str(response.get("done_reason", "")).lower()

        if done_reason == "length":
            return _unclear_result(
                "The model reached its output-token limit before returning "
                "classification JSON."
            )

        if message.get("thinking"):
            return _unclear_result(
                "The model returned reasoning but no final classification."
            )

        return _unclear_result(
            "The model returned an empty classification response."
        )

    try:
        result = json.loads(content)

    except (TypeError, json.JSONDecodeError):
        return _unclear_result(
            "The model did not return valid classification JSON."
        )

    if not isinstance(result, dict):
        return _unclear_result(
            "The model response was not a JSON object."
        )

    category = str(result.get("category", "Unclear")).strip()

    if category not in CLASSIFICATION_CATEGORIES:
        return _unclear_result(
            "The model returned an unsupported classification category."
        )

    try:
        confidence = float(result.get("confidence", 0.0))

        if not math.isfinite(confidence):
            confidence = 0.0
        else:
            confidence = max(0.0, min(1.0, confidence))

    except (TypeError, ValueError):
        confidence = 0.0

    rationale = str(
        result.get("rationale", "No reliable rationale returned.")
    ).strip()[:500]

    if not rationale:
        rationale = "No rationale returned by the model."

    return {
        "category": category,
        "confidence": confidence,
        "rationale": rationale,
    }

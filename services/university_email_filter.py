"""Exact-address filtering for University Outreach Agent Gmail messages.

This module deliberately does not match domains. A message is eligible only
when a parsed RFC email address exactly matches an active university address
saved in the application's Universities directory.
"""

from __future__ import annotations

from email.utils import getaddresses
from typing import Any, Iterable


def normalize_email(value: str | None) -> str:
    """Normalize an address for exact comparison without fuzzy matching."""
    return str(value or "").strip().strip("<>").strip().lower()


def extract_addresses(*header_values: str | None) -> set[str]:
    """Extract mailbox addresses from one or more RFC-style header values."""
    combined = ", ".join(str(value).strip() for value in header_values if value and str(value).strip())
    parsed = getaddresses([combined]) if combined else []
    return {
        address
        for _display_name, raw_address in parsed
        if (address := normalize_email(raw_address)) and "@" in address
    }


def active_university_index(rows: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Build an exact address -> university record index.

    Rows must represent active directory entries. The caller is responsible
    for excluding archived/deleted records before passing them here.
    """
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
    """Return exact matching universities for an incoming, sent, or draft.

    Incoming: From must match.
    Sent/draft: at least one To/Cc/Bcc recipient must match.
    The sender of an outgoing message is intentionally irrelevant.
    """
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
        raise ValueError("direction must be 'incoming', 'sent', or 'draft'.")

    # Exact set intersection. Do not replace this with a domain comparison.
    return [university_index[address] for address in sorted(candidates & university_index.keys())]


def gmail_queries_for_address(address: str) -> dict[str, str]:
    """Build narrow Gmail search queries; results still require header checks."""
    address = normalize_email(address)
    if not address or "@" not in address:
        raise ValueError("A valid university email address is required.")

    # Gmail search is only a candidate-retrieval optimization. Python performs
    # the authoritative exact-address check after fetching each full message.
    return {
        "incoming": f"from:{address}",
        "sent": f"in:sent {{to:{address} cc:{address} bcc:{address}}}",
        "draft": f"{{to:{address} cc:{address} bcc:{address}}}",
    }


def classify_incoming_message(ollama_client, subject: str, body: str) -> dict[str, Any]:
    """Conservatively classify a qualifying incoming university email.

    This function is intentionally called only after exact-address matching.
    It does not change the university's application status.
    """
    categories = (
        "Acceptance",
        "Rejection",
        "Acknowledgement",
        "Information Requested",
        "Eligibility",
        "Funding",
        "Program Information",
        "Follow-up Required",
        "Other",
        "Unclear",
    )
    prompt = f"""Classify this university email using exactly one category from this list:
{', '.join(categories)}

Rules:
- Acceptance requires explicit admission, selection, or approval of the applicant.
- Rejection requires an explicit rejection/denial of the applicant or application.
- A receipt confirmation, autoresponder, or 'we received your email' is Acknowledgement, never Acceptance.
- If the email is ambiguous, choose Unclear.
- Do not infer admission, funding, or eligibility from polite language.
- Return only valid JSON with keys category, confidence, rationale.
- confidence must be a number from 0 to 1; rationale must be one concise sentence.

Subject: {subject[:500]}
Email body:
{body[:9000]}
"""
    response = ollama_client._request(
        "/api/chat",
        {
            "model": ollama_client.model,
            "messages": [
                {"role": "system", "content": "You are a conservative email classification engine. Return JSON only."},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "format": "json",
            "options": {"temperature": 0, "num_predict": 180},
        },
    )
    import json

    content = response.get("message", {}).get("content", "")
    try:
        result = json.loads(content)
    except (TypeError, json.JSONDecodeError):
        return {"category": "Unclear", "confidence": 0.0, "rationale": "The model did not return valid classification JSON."}

    category = str(result.get("category", "Unclear")).strip()
    if category not in categories:
        category = "Unclear"
    try:
        confidence = max(0.0, min(1.0, float(result.get("confidence", 0.0))))
    except (TypeError, ValueError):
        confidence = 0.0
    rationale = str(result.get("rationale", "No reliable rationale returned.")).strip()[:500]
    return {"category": category, "confidence": confidence, "rationale": rationale}

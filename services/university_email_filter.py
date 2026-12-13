
"""Exact-address filtering and direction-aware AI classification.

Only messages exchanged with exact email addresses in the active university
directory are eligible for processing.

Supported directions:
    incoming: University -> User
    sent:     User -> University
    draft:    Unsent message addressed to a university
"""

from __future__ import annotations

import json
import math
import re
from email.utils import getaddresses
from typing import Any, Iterable


# ---------------------------------------------------------------------------
# EMAIL CLASSIFICATION TAXONOMIES
# ---------------------------------------------------------------------------

INCOMING_CATEGORIES = (
    "Acceptance",
    "Rejection",
    "Waiting List",
    "Acknowledgement",
    "Under Review",
    "Information Requested",
    "Documents Requested",
    "Eligibility",
    "Funding & Scholarship",
    "Program Information",
    "Interview & Meeting",
    "Follow-up Required",
    "Deferral",
    "Other",
    "Unclear",
)

SENT_CATEGORIES = (
    "Initial Inquiry",
    "Follow-up",
    "Exchange Application",
    "Course Equivalency",
    "Eligibility Inquiry",
    "Funding Inquiry",
    "Document Submission",
    "Information Request",
    "Interview / Meeting Response",
    "Thank You",
    "Other",
)

DRAFT_CATEGORIES = SENT_CATEGORIES

CLASSIFICATION_CATEGORIES_BY_DIRECTION = {
    "incoming": INCOMING_CATEGORIES,
    "sent": SENT_CATEGORIES,
    "draft": DRAFT_CATEGORIES,
}

CLASSIFICATION_CATEGORIES = INCOMING_CATEGORIES


# ---------------------------------------------------------------------------
# EXACT UNIVERSITY EMAIL MATCHING
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# CLASSIFICATION HELPERS
# ---------------------------------------------------------------------------

def _unclear_result(rationale: str) -> dict[str, Any]:
    """Return a safe fallback when classification cannot be trusted."""
    return {
        "category": "Unclear",
        "confidence": 0.0,
        "rationale": rationale,
    }


def _incoming_classification_rules() -> str:
    return """
INCOMING EMAIL CATEGORY DEFINITIONS:

1. Acceptance:
   An explicit, unambiguous offer of admission or selection to THIS
   applicant for the relevant exchange program or application.

2. Rejection:
   An explicit, unambiguous statement that THIS applicant or application
   has been rejected, denied, or not selected.

3. Waiting List:
   Explicit placement on a waiting list, waitlist, or reserve list.
   Ordinary pending applications do not qualify.

4. Acknowledgement:
   Confirmation that an email, application, or documents were received.
   An acknowledgement is NEVER an acceptance.

5. Under Review:
   Explicit confirmation that the application is being evaluated,
   reviewed, or considered, without a final decision.

6. Information Requested:
   The university asks the applicant for additional information,
   explanations, or details that are not primarily documents.

7. Documents Requested:
   The university explicitly requests transcripts, certificates,
   forms, identification, or other supporting documents.

8. Eligibility:
   Explanation or evaluation of eligibility requirements.

9. Funding & Scholarship:
   Scholarships, grants, financial aid, stipends, or funding decisions.

10. Program Information:
    Exchange program details, courses, curriculum, dates, or structure.

11. Interview & Meeting:
    Interview invitations, meeting invitations, or scheduling details.

12. Follow-up Required:
    The university explicitly asks the applicant to respond or take
    a specific action that does not fit a more specific category.

13. Deferral:
    An application or decision has explicitly been deferred to a
    later intake, semester, or period.

14. Other:
    Relevant university correspondence not covered above.

15. Unclear:
    Insufficient evidence for reliable classification.

INCOMING CLASSIFICATION RULES:
- Do not infer acceptance from polite or encouraging language.
- Do not infer rejection from delays or pending decisions.
- Waiting List requires an explicit waiting-list decision.
- Receipt confirmation is Acknowledgement, not Acceptance.
- Under Review is not Acceptance.
- "Approved" alone is not an admission decision. Identify what was approved.
- Conditional offers are not final Acceptance.
- A nomination awaiting confirmation is not final Acceptance.
- Requests for further documents are not Acceptance.
- If no final applicant-level decision is communicated, choose the
  appropriate non-final category.
- Select the primary purpose of the message.
- Be conservative when evidence is insufficient.
"""


def _outgoing_classification_rules() -> str:
    return """
OUTGOING EMAIL CATEGORY DEFINITIONS:

1. Initial Inquiry:
   First contact asking about an exchange opportunity or collaboration.

2. Follow-up:
   Requesting an update or continuing an earlier conversation.

3. Exchange Application:
   Formal application or expression of interest in an exchange program.

4. Course Equivalency:
   Asking about course matching, academic credit, or transferability.

5. Eligibility Inquiry:
   Asking whether the applicant meets eligibility requirements.

6. Funding Inquiry:
   Asking about scholarships, financial assistance, or funding.

7. Document Submission:
   Sending transcripts, certificates, forms, or requested documents.

8. Information Request:
   Asking about program details, deadlines, courses, or requirements.

9. Interview / Meeting Response:
   Responding to an interview or meeting invitation.

10. Thank You:
    Primarily expressing thanks or appreciation.

11. Other:
    Outgoing correspondence not covered above.

OUTGOING CLASSIFICATION RULES:
- Classify the purpose of the message, not its grammatical format.
- A follow-up asking about application progress is Follow-up.
- An email sending requested transcripts is Document Submission.
- An email asking about course credit transfer is Course Equivalency.
- Choose the primary purpose when several topics appear.
- Do not classify a draft or sent email as an incoming university decision.
"""


def _build_classification_prompt(
    subject: str,
    body: str,
    direction: str,
) -> str:
    """Build a direction-specific classification prompt."""

    if direction == "incoming":
        category_list = INCOMING_CATEGORIES
        rules = _incoming_classification_rules()

    elif direction == "sent":
        category_list = SENT_CATEGORIES
        rules = _outgoing_classification_rules()

    elif direction == "draft":
        category_list = DRAFT_CATEGORIES
        rules = _outgoing_classification_rules()

    else:
        raise ValueError(
            "direction must be 'incoming', 'sent', or 'draft'."
        )

    return f"""Classify this university email.

EMAIL DIRECTION: {direction.upper()}

You MUST select exactly ONE category from this direction's category list.

ALLOWED CATEGORIES:
{json.dumps(category_list, ensure_ascii=False)}

{rules}

GENERAL RULES:
- Never invent information that is not present in the email.
- Classify the primary purpose of the email.
- Do not use categories belonging to another email direction.
- If the email is ambiguous, choose Unclear.
- Return a confidence value between 0.0 and 1.0.
- The rationale must be one concise factual sentence.
- Do not recommend or perform changes to university application status.

Return ONLY valid JSON:

{{
    "category": "one allowed category",
    "confidence": 0.0,
    "rationale": "One concise sentence explaining the classification."
}}

Subject:
{str(subject or "")[:500]}

Email body:
{str(body or "")[:9000]}
"""


# ---------------------------------------------------------------------------
# INDEPENDENT FINAL-DECISION EVIDENCE CHECK
# ---------------------------------------------------------------------------

def has_explicit_admission_decision(
    subject: str,
    body: str,
    category: str,
) -> bool:
    """Check for explicit applicant-level acceptance/rejection language.

    The AI category is not sufficient evidence by itself. This independent
    phrase gate deliberately favors false negatives over false acceptance.

    A message that fails this check must not move a university to Accepted
    or Declined. It can still be stored and classified as correspondence.
    """
    category = str(category or "").strip()
    text = f"{subject or ''}\n{body or ''}".lower()
    text = re.sub(r"\s+", " ", text)

    if category == "Acceptance":
        patterns = (
            r"we are pleased to (?:offer you|inform you that you have been selected)",
            r"your application has been accepted",
            r"you have been (?:admitted|accepted|selected) for",
            r"we hereby offer you (?:admission|a place|a position)",
            r"offer of admission",
            r"you have received an offer of",
        )

    elif category == "Rejection":
        patterns = (
            r"we regret to inform you",
            r"your application has been rejected",
            r"your application was unsuccessful",
            r"you have not been selected",
            r"we are unable to offer you admission",
            r"you have not been admitted",
            r"we cannot offer you a place",
        )

    else:
        return False

    return any(re.search(pattern, text) for pattern in patterns)


# ---------------------------------------------------------------------------
# DIRECTION-AWARE OLLAMA CLASSIFICATION
# ---------------------------------------------------------------------------

def classify_message(
    ollama_client,
    subject: str,
    body: str,
    direction: str,
) -> dict[str, Any]:
    """Classify an incoming, sent, or draft university email.

    This function only classifies email content. It never changes
    university application statuses or manually assigned categories.
    """

    direction = str(direction or "").strip().lower()

    if direction not in CLASSIFICATION_CATEGORIES_BY_DIRECTION:
        raise ValueError(
            "direction must be 'incoming', 'sent', or 'draft'."
        )

    allowed_categories = CLASSIFICATION_CATEGORIES_BY_DIRECTION[direction]

    prompt = _build_classification_prompt(
        subject=subject,
        body=body,
        direction=direction,
    )

    response = ollama_client._request(
        "/api/chat",
        {
            "model": ollama_client.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a conservative university email "
                        "classification engine. Follow the supplied "
                        "direction-specific categories exactly. "
                        "Do not explain your reasoning. "
                        "Return only the requested JSON object."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            "stream": False,
            "format": "json",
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
                "The model reached its output-token limit before "
                "returning classification JSON."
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

    if category not in allowed_categories:
        return _unclear_result(
            "The model returned a category that is not allowed "
            f"for {direction} emails."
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


def classify_incoming_message(
    ollama_client,
    subject: str,
    body: str,
) -> dict[str, Any]:
    """Backward-compatible incoming email classification function."""
    return classify_message(
        ollama_client=ollama_client,
        subject=subject,
        body=body,
        direction="incoming",
    )

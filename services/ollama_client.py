import json
import re
import urllib.error
import urllib.request


class OllamaError(RuntimeError):
    """Raised when Ollama is unavailable or returns invalid output."""


class OllamaClient:
    DEFAULT_HOST = "http://127.0.0.1:11434"
    DEFAULT_MODEL = "qwen3.5:0.8b"

    def __init__(self, model=DEFAULT_MODEL, host=DEFAULT_HOST, timeout=180):
        self.model = str(model).strip()
        self.host = str(host).rstrip("/")
        self.timeout = timeout

        if not self.model:
            raise ValueError("An Ollama model name is required.")

    def _request(self, endpoint, payload=None):
        url = f"{self.host}{endpoint}"
        data = None
        headers = {}

        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = urllib.request.Request(
            url,
            data=data,
            headers=headers,
            method="POST" if payload is not None else "GET",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            raise OllamaError(
                f"Ollama returned HTTP {error.code}: {details}"
            ) from error
        except urllib.error.URLError as error:
            raise OllamaError(
                "Cannot connect to Ollama. Make sure Ollama is running "
                "on this computer."
            ) from error
        except TimeoutError as error:
            raise OllamaError(
                "The Ollama request timed out. Try again or use a smaller model."
            ) from error
        except json.JSONDecodeError as error:
            raise OllamaError("Ollama returned invalid JSON.") from error

    def is_available(self):
        try:
            self._request("/api/tags")
            return True
        except OllamaError:
            return False

    def get_available_models(self):
        result = self._request("/api/tags")
        return [
            item.get("name", "")
            for item in result.get("models", [])
            if item.get("name")
        ]

    def get_available_generation_models(self):
        """Return installed text-generation models, excluding embedding-only models."""
        models = self.get_available_models()
        generation_models = []

        for model_name in models:
            lowered = model_name.lower()
            if any(token in lowered for token in ("embed", "embedding", "rerank")):
                continue

            try:
                details = self._request("/api/show", {"model": model_name})
                capabilities = details.get("capabilities")
                if isinstance(capabilities, list):
                    normalized = {str(value).lower() for value in capabilities}
                    if "embedding" in normalized and not (
                        {"completion", "generate", "chat"} & normalized
                    ):
                        continue
            except OllamaError:
                # Compatibility with Ollama versions without /api/show capabilities.
                pass

            generation_models.append(model_name)

        return generation_models

    def get_loaded_models(self):
        """Return model names currently resident in Ollama memory."""
        result = self._request("/api/ps")
        models = result.get("models", [])
        if not isinstance(models, list):
            raise OllamaError("Ollama returned an invalid loaded-model list.")
        loaded = []
        for item in models:
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("model")
            if name:
                loaded.append(str(name))
        return loaded

    def is_model_loaded(self):
        """Check whether this exact selected model is currently loaded."""
        return self.model in self.get_loaded_models()

    def load_model(self, keep_alive="10m"):
        """Load the selected generation model by performing a small real inference."""
        if not self.is_available():
            raise OllamaError(
                "Ollama is not running or cannot be reached. Start Ollama and try again."
            )

        available = self.get_available_generation_models()
        if self.model not in available:
            raise OllamaError(
                f"The selected model '{self.model}' is not installed as a text-generation model. "
                "Refresh the model list or install the model first."
            )

        if self.is_model_loaded():
            return {"model": self.model, "loaded": True, "already_loaded": True}

        # /api/chat loads the model into memory. A tiny inference is intentional:
        # merely selecting a model or seeing it in /api/tags does not load it.
        response = self._request(
            "/api/chat",
            {
                "model": self.model,
                "messages": [{"role": "user", "content": "Reply with READY."}],
                "stream": False,
                "keep_alive": keep_alive,
                "options": {"num_predict": 1, "temperature": 0},
            },
        )
        if not isinstance(response, dict) or not isinstance(response.get("message"), dict):
            raise OllamaError(
                f"Ollama did not return a valid readiness response for '{self.model}'."
            )

        loaded_models = self.get_loaded_models()
        if self.model not in loaded_models:
            raise OllamaError(
                f"Ollama responded, but '{self.model}' was not present in its loaded-model list. "
                "The model may have failed to load or may have been unloaded immediately."
            )

        return {"model": self.model, "loaded": True, "already_loaded": False}

    def ensure_model_loaded(self):
        """Guarantee that the selected model is resident before an AI operation."""
        return self.load_model()

    @staticmethod
    def _clean_content(content):
        if not isinstance(content, str) or not content.strip():
            raise OllamaError("The model returned an empty response.")

        content = content.strip()
        if "</think>" in content:
            content = content.rsplit("</think>", 1)[-1].strip()

        if content.startswith("```"):
            lines = content.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            content = "\n".join(lines).strip()

        return content

    @classmethod
    def _parse_json(cls, content):
        content = cls._clean_content(content)
        try:
            result = json.loads(content)
        except json.JSONDecodeError as error:
            raise OllamaError(
                "The model did not return valid JSON. No draft was saved."
            ) from error
        if not isinstance(result, dict):
            raise OllamaError("The model response must be a JSON object.")
        return result

    @classmethod
    def _parse_plain_email(cls, content, include_review=False):
        """Parse a clearly labeled Subject/Body response when JSON is not returned."""
        content = cls._clean_content(content)
        subject_match = re.search(
            r"(?im)^\s*(?:\*\*)?subject(?:\s+line)?(?:\*\*)?\s*:\s*(.+?)\s*$",
            content,
        )
        body_match = re.search(
            r"(?im)^\s*(?:\*\*)?body(?:\*\*)?\s*:\s*",
            content,
        )
        if not subject_match or not body_match:
            raise OllamaError(
                "The model returned text, but it did not provide clearly labeled "
                "Subject and Body fields. No draft was created. Try generating again."
            )

        subject = subject_match.group(1).strip().strip("* ")
        body = content[body_match.end():].strip()
        body = re.sub(r"(?im)^\s*(?:\*\*)?(?:changes|concerns)(?:\*\*)?\s*:\s*.*$", "", body).strip()
        if not subject or not body:
            raise OllamaError("The model returned an empty subject or email body.")

        parsed = {"subject": subject, "body": body}
        if include_review:
            parsed["changes"] = []
            parsed["concerns"] = []
        return parsed

    @classmethod
    def _parse_email(cls, content, include_review=False):
        content = cls._clean_content(content)
        try:
            result = json.loads(content)
        except json.JSONDecodeError:
            return cls._parse_plain_email(content, include_review=include_review)

        if not isinstance(result, dict):
            raise OllamaError("The model response must be a JSON object.")
        subject = result.get("subject")
        body = result.get("body")

        if not isinstance(subject, str) or not subject.strip():
            raise OllamaError("The generated email subject is missing.")
        if not isinstance(body, str) or not body.strip():
            raise OllamaError("The generated email body is missing.")

        parsed = {"subject": subject.strip(), "body": body.strip()}
        if include_review:
            changes = result.get("changes", [])
            concerns = result.get("concerns", [])
            parsed["changes"] = [str(item).strip() for item in changes if str(item).strip()] if isinstance(changes, list) else []
            parsed["concerns"] = [str(item).strip() for item in concerns if str(item).strip()] if isinstance(concerns, list) else []
        return parsed

    def _chat_for_email(self, system_prompt, user_prompt, temperature=0.25, include_review=False):
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt.strip()},
                {"role": "user", "content": user_prompt.strip()},
            ],
            # Qwen3.5 can spend most of a small token budget on its thinking
            # trace. Disable thinking for routine email tasks so the final
            # answer is generated within the available output budget.
            "think": False,
            # Do not force Ollama JSON mode here: some Qwen3.5 versions do not
            # honor format=json when thinking is disabled. The parser accepts
            # valid JSON or clearly labeled Subject/Body text.
            "stream": False,
            "options": {"temperature": temperature, "num_predict": 1400},
        }
        response = self._request("/api/chat", payload)
        message = response.get("message") if isinstance(response, dict) else None
        if not isinstance(message, dict):
            raise OllamaError("Ollama returned an incomplete chat response (message object missing).")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            thinking_length = len(message.get("thinking", "")) if isinstance(message.get("thinking", ""), str) else 0
            if thinking_length:
                raise OllamaError(
                    "Ollama returned no final answer text (only a thinking trace). "
                    "The application requested thinking to be disabled. Check your Ollama version and model."
                )
            raise OllamaError("The model returned an empty final response. No draft was created.")
        return self._parse_email(content, include_review=include_review)

    def write_email(self, instructions):
        """Compose a new email from a natural-language prompt."""
        instructions = str(instructions).strip()
        if not instructions:
            raise ValueError("Email writing instructions are required.")

        system_prompt = """
You are a professional academic and university-outreach email writer.
Write a complete, concise, respectful email using only facts provided by
 the user. Do not invent names, institutions, degrees, partnerships,
scholarships, programs, contacts, deadlines, or eligibility rules.
For missing facts, use clear editable placeholders such as [Your Name],
[Your University], [University Name], or [Country]. Preserve the user's
purpose. Return only JSON with exactly two string fields: subject and body.
Do not add explanations or Markdown fences.
"""
        user_prompt = f"""
EMAIL REQUIREMENTS:
{instructions}

Write a useful subject and the complete email body. Use placeholders for
missing personal or institutional details. Return JSON:
{{"subject": "Email subject", "body": "Complete email body"}}
"""
        return self._chat_for_email(system_prompt, user_prompt, temperature=0.35)

    def improve_email(self, subject, body, university_names=None):
        """Proofread and improve a supplied email without changing its intent."""
        subject = str(subject).strip()
        body = str(body).strip()
        university_names = [str(name).strip() for name in (university_names or []) if str(name).strip()]
        if not subject or not body:
            raise ValueError("Both email subject and body are required.")

        names_text = ", ".join(university_names) if university_names else "No target university names supplied yet."
        system_prompt = """
You are a rigorous professional email proofreader for university outreach.
Check the subject and body for grammar, spelling, punctuation, clarity,
awkward phrasing, consistency, and institutional-name mistakes.
Preserve the writer's meaning, voice, and all factual claims. Do not add
facts, partnerships, program details, dates, people, or institutional
claims. Correct only errors you can identify from the supplied text.
Do not guess how an unfamiliar institution name should be spelled. If a
name or factual reference may be wrong but cannot be verified from the
provided information, leave it unchanged and explain the uncertainty in
"concerns". Return only JSON with string fields "subject" and "body",
and arrays "changes" and "concerns". If no changes are needed, return an
empty changes array. No Markdown fences or explanation outside JSON.
"""
        user_prompt = f"""
KNOWN TARGET UNIVERSITY NAMES (if any):
{names_text}

EMAIL SUBJECT:
{subject}

EMAIL BODY:
{body}

Return corrected subject and body plus a concise list of changes and any
uncertain facts/names that the user should verify.
"""
        return self._chat_for_email(
            system_prompt,
            user_prompt,
            temperature=0.15,
            include_review=True,
        )

    def generalize_email(self, subject, body):
        """Convert a specific email into an institution-independent reusable template."""
        subject = str(subject).strip()
        body = str(body).strip()
        if not subject or not body:
            raise ValueError("Both email subject and body are required.")

        system_prompt = """
You convert university outreach emails into reusable, institution-independent
email templates. Preserve the original purpose, tone, and meaning.
Replace recipient institution names with [University Name]. Replace a
specific office name with [International Office] where appropriate.
Replace a sender institution with [Your University], a person's name with
[Your Name], specific locations with [Location] or [Country], and specific
program names with [Program Name] only when they are institution-specific.
Do not change generic factual language into claims that are universally
true. Do not invent information or delete important intent. If an entity's
role is unclear, use a cautious placeholder and mention it in concerns.
Return only JSON with string fields "subject" and "body", and arrays
"changes" and "concerns". No Markdown fences or extra text.
"""
        user_prompt = f"""
EMAIL SUBJECT:
{subject}

EMAIL BODY:
{body}

Generalize this email so it can be reused for different universities.
Use square-bracket placeholders, including [University Name], wherever
institution-specific details must later be replaced.
"""
        return self._chat_for_email(
            system_prompt,
            user_prompt,
            temperature=0.1,
            include_review=True,
        )

    def personalize_email(self, master_subject, master_body, university_name, country):
        """Personalize one email using only user-supplied institution facts."""
        master_subject = str(master_subject).strip()
        master_body = str(master_body).strip()
        university_name = str(university_name).strip()
        country = str(country).strip()

        if not university_name:
            raise ValueError("University name is required.")
        if not master_subject or not master_body:
            raise ValueError("The master email is incomplete.")

        system_prompt = """
You are a careful university outreach email editor.
Personalize the supplied email for one target university. Use only the
provided university name and country. Do not invent institutional facts,
exchange agreements, programs, scholarships, departments, professors,
deadlines, eligibility rules, contacts, or existing partnerships.
Preserve the original purpose and factual meaning. Improve wording only
where needed. Replace references to another university only when doing so
is factually appropriate. Return only JSON with exactly two string fields:
subject and body. No Markdown fences or explanations.
"""
        user_prompt = f"""
TARGET UNIVERSITY: {university_name}
COUNTRY: {country or 'Not supplied'}

MASTER SUBJECT:
{master_subject}

MASTER BODY:
{master_body}

Create the personalized version. Use the supplied institution name only
where appropriate and do not add unsupported institutional claims.
"""
        return self._chat_for_email(system_prompt, user_prompt, temperature=0.2)

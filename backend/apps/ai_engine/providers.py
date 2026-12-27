import json
import re
from abc import ABC, abstractmethod

import httpx
from django.conf import settings


class LLMProviderError(Exception):
    pass


class BaseLLMProvider(ABC):
    provider_name: str = "base"
    model_name: str = "unknown"

    @abstractmethod
    def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        raise NotImplementedError


class GeminiProvider(BaseLLMProvider):
    provider_name = "gemini"

    def __init__(self, api_key: str, model_name: str, timeout: int = 25):
        self.api_key = api_key
        self.model_name = model_name
        self.timeout = timeout

    def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent"
        )
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "responseMimeType": "application/json",
            },
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as exc:
            detail = ""
            try:
                detail = exc.response.json().get("error", {}).get("message", "")
            except Exception:
                detail = exc.response.text[:250]
            raise LLMProviderError(
                f"Gemini API error ({exc.response.status_code}) for model '{self.model_name}': {detail}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Gemini API connection failed: {type(exc).__name__}") from exc

        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(f"Unexpected Gemini response structure: {data}") from exc


class GroqProvider(BaseLLMProvider):
    provider_name = "groq"

    def __init__(self, api_key: str, model_name: str, timeout: int = 25):
        self.api_key = api_key
        self.model_name = model_name
        self.timeout = timeout

    def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model_name,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Groq API request failed: {exc}") from exc

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(f"Unexpected Groq response structure: {data}") from exc


class LocalFallbackProvider(BaseLLMProvider):
    """
    Deterministic development/offline fallback used ONLY when no live API key is set
    and LLM_ALLOW_FALLBACK=True. Clearly flagged in AIGenerationLog as provider='fallback'.
    """

    provider_name = "fallback"
    model_name = "local-template-v1"

    def generate_json(self, system_instruction: str, user_prompt: str) -> str:
        topic_match = re.search(r"Topic:\s*(.+)", user_prompt)
        diff_match = re.search(r"Difficulty Level:\s*(\w+)", user_prompt)
        count_match = re.search(r"Generate exactly\s+(\d+)\s+unique", user_prompt)
        course_match = re.search(r"Course:\s*(.+)", user_prompt)

        topic = topic_match.group(1).strip() if topic_match else "Core Topic"
        difficulty = diff_match.group(1).strip().upper() if diff_match else "MEDIUM"
        count = int(count_match.group(1)) if count_match else 5
        course = course_match.group(1).strip() if course_match else "Course"

        material_match = re.search(r"<REFERENCE_MATERIAL>(.*?)</REFERENCE_MATERIAL>", user_prompt, re.S)
        excerpt = ""
        if material_match:
            sentences = [s.strip() for s in re.split(r"[.!?]+", material_match.group(1)) if len(s.strip()) > 35]
            if sentences:
                excerpt = sentences[0][:140]

        templates = [
            (
                f"Which statement best describes the primary purpose of {topic} in {course}?",
                f"It provides a structured framework to solve {topic.lower()} problems accurately.",
                "It replaces all database indexing and caching mechanisms globally.",
                "It disables security checks to maximize compile-time execution.",
                "It is only applicable to legacy desktop printing drivers.",
                "A",
                f"{topic} establishes core foundational principles and structured techniques used in {course}.",
            ),
            (
                f"When applying {topic} at a {difficulty.lower()} level, which practice is most reliable?",
                "Skipping requirement validation to ship faster",
                f"Verifying core invariants and edge cases specific to {topic}",
                "Hardcoding arbitrary outputs directly in the presentation layer",
                "Ignoring error boundaries and telemetry logs",
                "B",
                f"Validating core invariants ensures predictable correctness when working with {topic}.",
            ),
            (
                f"What is a common misconception learners encounter when studying {topic}?",
                "That conceptual clarity helps prevent implementation bugs",
                "That testing edge cases improves reliability",
                f"That {topic} works identically regardless of constraints or trade-offs",
                "That documentation clarifies design assumptions",
                "C",
                f"Real-world engineering with {topic} always requires evaluating context-specific constraints and trade-offs.",
            ),
            (
                f"Which diagnostic step should you take first if a {topic} solution produces unexpected results?",
                "Delete all historical records immediately",
                "Disable authentication middleware permanently",
                "Increase font size in the dashboard UI",
                f"Inspect inputs, assumptions, and intermediate states related to {topic}",
                "D",
                "Systematic root-cause analysis begins by verifying inputs, assumptions, and intermediate state transitions.",
            ),
            (
                f"In a peer review covering {topic}, what indicates a well-engineered design?",
                "Clear modularity, measurable invariants, and documented trade-offs",
                "Undocumented global mutable state across all modules",
                "Duplicating business logic across client and server without checks",
                "Suppressing all runtime exceptions silently",
                "A",
                f"Strong {topic} designs remain modular, testable, and explicit about their assumptions and invariants.",
            ),
            (
                f"Which metric best evaluates practical mastery of {topic}?",
                "Total number of browser tabs opened",
                "Consistent accuracy on both conceptual and applied problems",
                "Length of variable names in source code",
                "Number of unreviewed draft questions created",
                "B",
                f"Mastery of {topic} is demonstrated through consistent performance across conceptual and applied tasks.",
            ),
        ]

        if excerpt:
            templates[0] = (
                f'Based on the uploaded course notes ("{excerpt}..."), what key focus should students prioritize in {topic}?',
                f"Understanding the core mechanism described in the {topic} reference notes",
                "Memorizing unrelated stylesheet hex codes only",
                "Ignoring the referenced definitions during assessment",
                "Disabling input validation for faster submissions",
                "A",
                f"The uploaded {topic} material directly emphasizes the core concepts summarized in the prompt.",
            )

        questions = []
        for idx in range(count):
            t = templates[idx % len(templates)]
            suffix = "" if idx < len(templates) else f" (Set {idx // len(templates) + 1})"
            questions.append(
                {
                    "question_text": t[0] + suffix,
                    "option_a": t[1],
                    "option_b": t[2],
                    "option_c": t[3],
                    "option_d": t[4],
                    "correct_option": t[5],
                    "explanation": t[6],
                }
            )
        return json.dumps({"questions": questions})


def get_llm_provider() -> BaseLLMProvider:
    provider = settings.LLM_PROVIDER
    timeout = settings.LLM_TIMEOUT_SECONDS

    if provider == "gemini" and settings.GEMINI_API_KEY:
        return GeminiProvider(settings.GEMINI_API_KEY, settings.GEMINI_MODEL, timeout=timeout)
    if provider == "groq" and settings.GROQ_API_KEY:
        return GroqProvider(settings.GROQ_API_KEY, settings.GROQ_MODEL, timeout=timeout)
    if settings.GEMINI_API_KEY:
        return GeminiProvider(settings.GEMINI_API_KEY, settings.GEMINI_MODEL, timeout=timeout)
    if settings.GROQ_API_KEY:
        return GroqProvider(settings.GROQ_API_KEY, settings.GROQ_MODEL, timeout=timeout)

    if provider == "mock" or settings.LLM_ALLOW_FALLBACK:
        return LocalFallbackProvider()

    raise LLMProviderError(
        "No LLM API key configured. Set GEMINI_API_KEY or GROQ_API_KEY in server environment variables."
    )


def extract_json_payload(raw_text: str) -> dict:
    """Safely parse JSON even if wrapped in markdown code fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.S)
        if not match:
            raise LLMProviderError("LLM response did not contain valid JSON.")
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise LLMProviderError(f"Malformed JSON from LLM: {exc}") from exc

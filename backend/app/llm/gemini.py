"""Thin, defensive wrapper around Google Gemini.

- JSON mode (response_mime_type) + Pydantic validation on every call
- retries with exponential back-off for transient errors
- hard timeout, so one slow call cannot hang a worker
- returns None instead of raising: callers fall back to the deterministic engine
"""
import io
import json
import logging
import time
from typing import TypeVar

from PIL import Image
from pydantic import BaseModel, ValidationError

from app.core.config import settings

log = logging.getLogger("trustlens.llm")
T = TypeVar("T", bound=BaseModel)

_client = None


def _get_client():
    global _client
    if _client is None and settings.llm_enabled:
        from google import genai
        from google.genai import types

        _client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=settings.LLM_TIMEOUT_SECONDS * 1000),
        )
    return _client


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    return text.strip()


def generate_json(prompt: str, schema: type[T], image_bytes: bytes | None = None, retries: int = 2) -> T | None:
    client = _get_client()
    if client is None:
        return None
    from google.genai import types

    contents: list = [prompt]
    if image_bytes:
        contents.append(Image.open(io.BytesIO(image_bytes)))

    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1),
            )
            return schema.model_validate(json.loads(_strip_fences(response.text or "")))
        except (ValidationError, json.JSONDecodeError) as exc:
            log.warning("Gemini returned invalid JSON (attempt %s): %s", attempt + 1, exc)
        except Exception as exc:  # network, quota, safety block …
            log.warning("Gemini call failed (attempt %s): %s", attempt + 1, exc)
        if attempt < retries:
            time.sleep(1.5 * (2**attempt))
    return None


def embed(texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]] | None:
    client = _get_client()
    if client is None or not settings.USE_EMBEDDINGS or not texts:
        return None
    from google.genai import types

    try:
        out: list[list[float]] = []
        for i in range(0, len(texts), 50):
            res = client.models.embed_content(
                model=settings.GEMINI_EMBEDDING_MODEL,
                contents=texts[i : i + 50],
                config=types.EmbedContentConfig(task_type=task, output_dimensionality=768),
            )
            out.extend([list(e.values) for e in res.embeddings])
        return out
    except Exception as exc:
        log.warning("Embedding call failed, using keyword retrieval only: %s", exc)
        return None

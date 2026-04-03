import httpx
import json
from pathlib import Path
from typing import Optional

from config.settings import settings
from config.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 1.1  slugify
# ---------------------------------------------------------------------------

_DIACRITIC_MAP = {
    "ą": "a", "ę": "e", "ó": "o", "ś": "s",
    "ź": "z", "ż": "z", "ć": "c", "ń": "n", "ł": "l",
    "Ą": "a", "Ę": "e", "Ó": "o", "Ś": "s",
    "Ź": "z", "Ż": "z", "Ć": "c", "Ń": "n", "Ł": "l",
}

import re

_SLUG_RE = re.compile(r"^[a-z0-9_]+$")


def slugify(text: str) -> str:
    """Normalise Polish text to a valid slug (^[a-z0-9_]+$).

    Steps:
    1. Replace Polish diacritics.
    2. Lowercase.
    3. Replace spaces and hyphens with underscores.
    4. Raise ValueError if result doesn't match ^[a-z0-9_]+$.
    """
    result = text
    for src, dst in _DIACRITIC_MAP.items():
        result = result.replace(src, dst)
    result = result.lower()
    result = result.replace(" ", "_").replace("-", "_")

    if not _SLUG_RE.match(result):
        raise ValueError(
            f"Cannot slugify {text!r}: result {result!r} contains characters "
            "outside [a-z0-9_]"
        )
    return result


# ---------------------------------------------------------------------------
# 1.4  load_notes
# ---------------------------------------------------------------------------

_NOTE_FILES = ("ogłoszenia.txt", "rozmowy.txt", "transakcje.txt")


def load_notes(notes_dir: Path) -> str:
    """Read the three Natan notes files and return their concatenated contents.

    Args:
        notes_dir: Directory that contains ogłoszenia.txt, rozmowy.txt,
                   transakcje.txt.

    Returns:
        Single string with all three file contents separated by clear headers.

    Raises:
        FileNotFoundError: If any of the three required files is missing.
    """
    parts: list[str] = []
    for filename in _NOTE_FILES:
        path = notes_dir / filename
        if not path.exists():
            raise FileNotFoundError(
                f"Required notes file not found: {path}. "
                f"Expected all of {_NOTE_FILES} inside {notes_dir}."
            )
        content = path.read_text(encoding="utf-8")
        parts.append(f"=== {filename} ===\n{content}")

    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# 1.7  APIClient + get_client() singleton
# ---------------------------------------------------------------------------


class APIClient:
    """Async HTTP client for the hub.ag3nts.org filesystem API."""

    def __init__(self, api_key: str, base_url: str, timeout: int = 60) -> None:
        self.api_key = api_key
        # We strip the trailing /verify if present to handle endpoints explicitly
        self.base_url = base_url.rstrip("/")
        if self.base_url.endswith("/verify"):
            self.base_url = self.base_url[:-7]
        
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout)
        logger.info(f"APIClient initialized with base_url: {self.base_url}")

    async def call(self, action: str, **kwargs) -> dict:
        """Send a single action to the /verify endpoint.
        
        Args:
            action: The action to perform (e.g., 'done', 'help').
            **kwargs: Parameters for the action.
            
        Returns:
            Parsed JSON response dict.
        """
        payload = {
            "apikey": self.api_key,
            "task": "filesystem",
            "answer": {"action": action, **kwargs}
        }
        logger.debug(f"APIClient.call request to /verify: {action}")
        resp = await self._client.post("/verify", json=payload)
        
        try:
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error(f"API Error Response ({resp.status_code}): {resp.text}")
            raise e
            
        return resp.json()

    async def batch(self, actions: list[dict]) -> dict:
        """POST all actions to /verify in a single request.

        Args:
            actions: List of action dicts (reset, createDirectory, createFile).

        Returns:
            Parsed JSON response dict.

        Raises:
            httpx.HTTPStatusError: For any non-2xx HTTP response.
        """
        payload = {
            "apikey": self.api_key,
            "task": "filesystem",
            "answer": actions,
        }
        logger.debug("APIClient.batch request payload size: %d actions", len(actions))

        resp = await self._client.post("/verify", json=payload)
        
        try:
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.error(f"API Error Response ({resp.status_code}): {resp.text}")
            raise e

        result = resp.json()
        return result

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self._client.aclose()


_api_client: Optional[APIClient] = None


def get_client() -> APIClient:
    """Singleton factory for APIClient."""
    global _api_client
    if _api_client is None:
        _api_client = APIClient(
            api_key=settings.verify_api_key,
            base_url=settings.verify_url,
        )
    return _api_client

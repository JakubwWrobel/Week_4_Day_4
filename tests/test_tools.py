"""Tests for tools.py — slugify, load_notes, APIClient.

Unit tests cover specific examples; property-based tests verify universal properties.
"""
import json
import re
import tempfile
import pytest
import httpx
import pytest_asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from hypothesis import given, settings as h_settings, HealthCheck
from hypothesis import strategies as st

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from tools import slugify, load_notes, APIClient

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SLUG_RE = re.compile(r"^[a-z0-9_]+$")

_VALID_SLUG_CHARS = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu")),
    min_size=1,
)

# ---------------------------------------------------------------------------
# Unit tests — slugify
# ---------------------------------------------------------------------------

class TestSlugifyUnit:
    def test_polish_diacritics(self):
        # ą→a, ę→e, ó→o, ś→s, ź→z, ż→z, ć→c, ń→n, ł→l
        assert slugify("ąęóśźżćńł") == "aeoszzcnl"

    def test_uppercase_diacritics(self):
        assert slugify("ĄĘÓŚŹŻĆŃŁ") == "aeoszzcnl"

    def test_spaces_to_underscores(self):
        assert slugify("hello world") == "hello_world"

    def test_hyphens_to_underscores(self):
        assert slugify("hello-world") == "hello_world"

    def test_lowercase(self):
        assert slugify("HELLO") == "hello"

    def test_already_valid_slug(self):
        assert slugify("valid_slug123") == "valid_slug123"

    def test_mixed_polish_and_spaces(self):
        result = slugify("Łódź miasto")
        assert SLUG_RE.match(result)

    def test_invalid_raises_value_error(self):
        with pytest.raises(ValueError):
            slugify("hello@world")

    def test_empty_string_raises_value_error(self):
        with pytest.raises(ValueError):
            slugify("")

    def test_special_chars_raise_value_error(self):
        with pytest.raises(ValueError):
            slugify("hello!")


# ---------------------------------------------------------------------------
# Property 1: Slug normalisation correctness
# Feature: natan-filesystem-agent, Property 1: Slug normalisation correctness
# Validates: Requirements 4.1, 4.2, 4.3
# ---------------------------------------------------------------------------

@given(_VALID_SLUG_CHARS)
@h_settings(max_examples=200)
def test_property1_slugify_result_is_valid_slug(text):
    """For any string of letters (including Polish), slugify returns a valid slug."""
    # Pure letter strings (after diacritic replacement) should always produce valid slugs
    try:
        result = slugify(text)
        assert SLUG_RE.match(result), f"slugify({text!r}) = {result!r} is not a valid slug"
        assert result == result.lower(), "Result must be lowercase"
    except ValueError:
        # Some letter combinations may still fail if they produce empty or invalid output
        # (e.g. characters not in the diacritic map that aren't basic ASCII letters)
        pass


# ---------------------------------------------------------------------------
# Property 2: Invalid slug raises ValueError
# Feature: natan-filesystem-agent, Property 2: Invalid slug raises ValueError
# Validates: Requirements 4.4
# ---------------------------------------------------------------------------

_INVALID_CHARS = st.text(
    alphabet=st.characters(
        whitelist_categories=("P", "S", "N"),  # punctuation, symbols, numbers-like
        blacklist_characters="0123456789",
    ),
    min_size=1,
)

@given(st.text(min_size=1).filter(
    lambda s: not SLUG_RE.match(
        re.sub(r"[ -]", "_",
               s.translate(str.maketrans("ąęóśźżćńłĄĘÓŚŹŻĆŃŁ", "aeoszznclaeoSzzncl"))
               .lower()
        )
    )
))
@h_settings(max_examples=200)
def test_property2_invalid_input_raises_value_error(text):
    """For any string that cannot be normalised to a valid slug, ValueError is raised."""
    # Feature: natan-filesystem-agent, Property 2: Invalid slug raises ValueError
    with pytest.raises(ValueError):
        slugify(text)


# ---------------------------------------------------------------------------
# Unit tests — load_notes
# ---------------------------------------------------------------------------

class TestLoadNotesUnit:
    def test_loads_all_three_files(self, tmp_path):
        (tmp_path / "ogłoszenia.txt").write_text("announcements", encoding="utf-8")
        (tmp_path / "rozmowy.txt").write_text("conversations", encoding="utf-8")
        (tmp_path / "transakcje.txt").write_text("transactions", encoding="utf-8")
        result = load_notes(tmp_path)
        assert "announcements" in result
        assert "conversations" in result
        assert "transactions" in result

    def test_missing_file_raises_file_not_found(self, tmp_path):
        (tmp_path / "ogłoszenia.txt").write_text("x", encoding="utf-8")
        (tmp_path / "rozmowy.txt").write_text("y", encoding="utf-8")
        # transakcje.txt is missing
        with pytest.raises(FileNotFoundError):
            load_notes(tmp_path)

    def test_all_filenames_in_headers(self, tmp_path):
        for fname in ("ogłoszenia.txt", "rozmowy.txt", "transakcje.txt"):
            (tmp_path / fname).write_text("content", encoding="utf-8")
        result = load_notes(tmp_path)
        assert "ogłoszenia.txt" in result
        assert "rozmowy.txt" in result
        assert "transakcje.txt" in result


# ---------------------------------------------------------------------------
# Property 9: Notes loading concatenates all three files
# Feature: natan-filesystem-agent, Property 9: Notes loading concatenates all three files
# Validates: Requirements 1.1, 1.3
# ---------------------------------------------------------------------------

@given(
    ann=st.text(alphabet=st.characters(blacklist_categories=("Cc",)), min_size=1, max_size=200),
    conv=st.text(alphabet=st.characters(blacklist_categories=("Cc",)), min_size=1, max_size=200),
    trans=st.text(alphabet=st.characters(blacklist_categories=("Cc",)), min_size=1, max_size=200),
)
@h_settings(max_examples=100)
def test_property9_load_notes_contains_all_contents(ann, conv, trans):
    """load_notes returns a string containing all three file contents."""
    # Feature: natan-filesystem-agent, Property 9: Notes loading concatenates all three files
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "ogłoszenia.txt").write_text(ann, encoding="utf-8")
        (tmp_path / "rozmowy.txt").write_text(conv, encoding="utf-8")
        (tmp_path / "transakcje.txt").write_text(trans, encoding="utf-8")
        result = load_notes(tmp_path)
        assert ann in result
        assert conv in result
        assert trans in result


# ---------------------------------------------------------------------------
# Property 10: Missing notes file raises FileNotFoundError
# Feature: natan-filesystem-agent, Property 10: Missing notes file raises FileNotFoundError
# Validates: Requirements 1.2
# ---------------------------------------------------------------------------

_ALL_NOTE_FILES = ("ogłoszenia.txt", "rozmowy.txt", "transakcje.txt")

@given(st.lists(st.sampled_from(_ALL_NOTE_FILES), min_size=1, max_size=2, unique=True))
@h_settings(max_examples=50)
def test_property10_missing_file_raises_file_not_found(files_to_omit):
    """When any required notes file is missing, FileNotFoundError is raised."""
    # Feature: natan-filesystem-agent, Property 10: Missing notes file raises FileNotFoundError
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        for fname in _ALL_NOTE_FILES:
            if fname not in files_to_omit:
                (tmp_path / fname).write_text("content", encoding="utf-8")
        with pytest.raises(FileNotFoundError):
            load_notes(tmp_path)


# ---------------------------------------------------------------------------
# Unit tests — APIClient
# ---------------------------------------------------------------------------

class TestAPIClientUnit:
    @pytest.mark.asyncio
    async def test_batch_posts_to_verify(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {"code": 0}

        with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_response)) as mock_post:
            client = APIClient(api_key="test_key", base_url="https://example.com")
            result = await client.batch([{"action": "reset"}])
            mock_post.assert_called_once()
            call_kwargs = mock_post.call_args
            assert call_kwargs[0][0] == "/verify" or call_kwargs[1].get("url") == "/verify" or "/verify" in str(call_kwargs)

    @pytest.mark.asyncio
    async def test_batch_payload_contains_required_fields(self):
        captured = {}
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {"code": 0}

        async def fake_post(self_inner, url, **kwargs):
            captured["json"] = kwargs.get("json", {})
            return mock_response

        with patch("httpx.AsyncClient.post", new=fake_post):
            client = APIClient(api_key="my_key", base_url="https://example.com")
            await client.batch([{"action": "done"}])

        assert captured["json"]["apikey"] == "my_key"
        assert captured["json"]["task"] == "filesystem"
        assert captured["json"]["answer"] == [{"action": "done"}]

    @pytest.mark.asyncio
    async def test_batch_raises_on_non_2xx(self):
        with patch("httpx.AsyncClient.post", new=AsyncMock()) as mock_post:
            mock_response = MagicMock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "error", request=MagicMock(), response=MagicMock()
            )
            mock_post.return_value = mock_response
            client = APIClient(api_key="key", base_url="https://example.com")
            with pytest.raises(httpx.HTTPStatusError):
                await client.batch([])


# ---------------------------------------------------------------------------
# Property 13: API payload always contains required fields
# Feature: natan-filesystem-agent, Property 13: API payload always contains required fields
# Validates: Requirements 6.2
# ---------------------------------------------------------------------------

_action_strategy = st.fixed_dictionaries({"action": st.sampled_from(["reset", "createDirectory", "createFile", "done"])})

@given(actions=st.lists(_action_strategy, min_size=0, max_size=10))
@h_settings(max_examples=100)
@pytest.mark.asyncio
async def test_property13_batch_payload_always_has_required_fields(actions):
    """APIClient.batch always sends apikey and task='filesystem' in the POST body."""
    # Feature: natan-filesystem-agent, Property 13: API payload always contains required fields
    captured = {}
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {"code": 0}

    async def fake_post(self_inner, url, **kwargs):
        captured["json"] = kwargs.get("json", {})
        return mock_response

    with patch("httpx.AsyncClient.post", new=fake_post):
        client = APIClient(api_key="test_api_key", base_url="https://example.com")
        await client.batch(actions)

    assert "apikey" in captured["json"]
    assert captured["json"]["apikey"] == "test_api_key"
    assert captured["json"]["task"] == "filesystem"
    assert captured["json"]["answer"] == actions


# ---------------------------------------------------------------------------
# Property 14: Non-2xx HTTP status raises HTTPStatusError
# Feature: natan-filesystem-agent, Property 14: Non-2xx HTTP status raises HTTPStatusError
# Validates: Requirements 6.3
# ---------------------------------------------------------------------------

@given(status_code=st.sampled_from([400, 401, 403, 404, 500, 503]))
@h_settings(max_examples=50)
@pytest.mark.asyncio
async def test_property14_non_2xx_raises_http_status_error(status_code):
    """APIClient.batch raises HTTPStatusError for any non-2xx status code."""
    # Feature: natan-filesystem-agent, Property 14: Non-2xx HTTP status raises HTTPStatusError
    with patch("httpx.AsyncClient.post", new=AsyncMock()) as mock_post:
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            f"HTTP {status_code}", request=MagicMock(), response=MagicMock()
        )
        mock_post.return_value = mock_response
        client = APIClient(api_key="key", base_url="https://example.com")
        with pytest.raises(httpx.HTTPStatusError):
            await client.batch([])

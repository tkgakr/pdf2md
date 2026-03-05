"""Tests for ClaudeOCRAdapter in adapters/claude_ocr_adapter.py.

anthropic.Anthropic client is mocked — no actual API calls are made.

Key contracts verified:
- system prompt uses top-level "system" field, NOT role:"system" in messages (plan H-2)
- exponential backoff: 1s → 2s → 4s, max 3 retries (plan M-2)
- timeout raises exception that propagates (plan M-4)
"""

import base64
from unittest.mock import MagicMock, patch

import pytest

from pdf2md.adapters.claude_ocr_adapter import ClaudeOCRAdapter
from pdf2md.ports.ocr_port import OCRPort, OCRResult, OCRTimeoutError


@pytest.fixture
def mock_client():
    return MagicMock()


@pytest.fixture
def adapter(mock_client):
    return ClaudeOCRAdapter(client=mock_client, model="claude-opus-4-6")


def _make_api_response(text: str) -> MagicMock:
    response = MagicMock()
    response.content = [MagicMock(text=text)]
    return response


# ---------------------------------------------------------------------------
# Port interface
# ---------------------------------------------------------------------------


class TestClaudeOCRAdapterPort:
    def test_is_instance_of_ocr_port(self, adapter):
        assert isinstance(adapter, OCRPort)


# ---------------------------------------------------------------------------
# API request structure
# ---------------------------------------------------------------------------


class TestClaudeOCRAdapterRequestStructure:
    def test_sends_image_as_base64(self, adapter, mock_client, sample_image_path):
        # Given
        mock_client.messages.create.return_value = _make_api_response("# Result")

        # When
        adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        # Then — image block present with valid base64
        call_kwargs = mock_client.messages.create.call_args.kwargs
        content = call_kwargs["messages"][0]["content"]
        image_block = next(b for b in content if b.get("type") == "image")
        assert image_block["source"]["type"] == "base64"
        assert image_block["source"]["media_type"] == "image/png"
        base64.b64decode(image_block["source"]["data"])  # must not raise

    def test_system_prompt_at_top_level_not_in_messages(
        self, adapter, mock_client, sample_image_path
    ):
        # Anthropic API contract: system prompt is a top-level "system" field (plan H-2)
        mock_client.messages.create.return_value = _make_api_response("# Result")

        adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        call_kwargs = mock_client.messages.create.call_args.kwargs
        # Must have top-level "system" field
        assert "system" in call_kwargs
        assert isinstance(call_kwargs["system"], str)
        assert len(call_kwargs["system"]) > 0
        # Must NOT use role:"system" inside messages
        for message in call_kwargs["messages"]:
            assert message.get("role") != "system"

    def test_uses_configured_model(self, adapter, mock_client, sample_image_path):
        mock_client.messages.create.return_value = _make_api_response("# Result")

        adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        call_kwargs = mock_client.messages.create.call_args.kwargs
        assert call_kwargs["model"] == "claude-opus-4-6"

    def test_sends_max_tokens_4096(self, adapter, mock_client, sample_image_path):
        mock_client.messages.create.return_value = _make_api_response("# Result")

        adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        call_kwargs = mock_client.messages.create.call_args.kwargs
        assert call_kwargs["max_tokens"] == 4096

    def test_message_role_is_user(self, adapter, mock_client, sample_image_path):
        mock_client.messages.create.return_value = _make_api_response("# Result")

        adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        call_kwargs = mock_client.messages.create.call_args.kwargs
        assert call_kwargs["messages"][0]["role"] == "user"

    def test_user_prompt_included_in_message_content(
        self, adapter, mock_client, sample_image_path
    ):
        mock_client.messages.create.return_value = _make_api_response("# Result")

        adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        call_kwargs = mock_client.messages.create.call_args.kwargs
        content = call_kwargs["messages"][0]["content"]
        text_blocks = [b for b in content if b.get("type") == "text"]
        assert len(text_blocks) >= 1
        combined_text = " ".join(b["text"] for b in text_blocks)
        # Prompt must include IMAGE_PLACEHOLDER_N instruction
        assert "IMAGE_PLACEHOLDER" in combined_text


# ---------------------------------------------------------------------------
# Response handling
# ---------------------------------------------------------------------------


class TestClaudeOCRAdapterResponse:
    def test_returns_ocr_result(self, adapter, mock_client, sample_image_path):
        mock_client.messages.create.return_value = _make_api_response("# Title\n\n本文")

        result = adapter.process_page(sample_image_path, page_number=3, image_refs=[])

        assert isinstance(result, OCRResult)

    def test_result_page_number_matches_input(
        self, adapter, mock_client, sample_image_path
    ):
        mock_client.messages.create.return_value = _make_api_response("content")

        result = adapter.process_page(sample_image_path, page_number=7, image_refs=[])

        assert result.page_number == 7

    def test_result_markdown_matches_api_response(
        self, adapter, mock_client, sample_image_path
    ):
        mock_client.messages.create.return_value = _make_api_response(
            "# Title\n\n本文内容"
        )

        result = adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        assert result.markdown == "# Title\n\n本文内容"


# ---------------------------------------------------------------------------
# Retry on rate limit (plan M-2: exponential backoff 1s → 2s → 4s, max 3 retries)
# ---------------------------------------------------------------------------


class TestClaudeOCRAdapterRetry:
    def test_retries_on_rate_limit_and_succeeds(
        self, adapter, mock_client, sample_image_path
    ):
        # Given — first two calls fail with RateLimitError, third succeeds
        from anthropic import RateLimitError

        mock_response = MagicMock()
        mock_response.status_code = 429
        rate_limit_err = RateLimitError(
            message="rate limit exceeded",
            response=mock_response,
            body={},
        )
        mock_client.messages.create.side_effect = [
            rate_limit_err,
            rate_limit_err,
            _make_api_response("# Success"),
        ]

        # When
        with patch("time.sleep"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=[]
            )

        # Then
        assert result.markdown == "# Success"
        assert mock_client.messages.create.call_count == 3

    def test_raises_after_exceeding_three_retries(
        self, adapter, mock_client, sample_image_path
    ):
        # Given — all four attempts (1 initial + 3 retries) fail
        from anthropic import RateLimitError

        mock_response = MagicMock()
        mock_response.status_code = 429
        rate_limit_err = RateLimitError(
            message="rate limit exceeded",
            response=mock_response,
            body={},
        )
        mock_client.messages.create.side_effect = rate_limit_err

        # When / Then
        with patch("time.sleep"), pytest.raises(RateLimitError):
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        # 1 initial attempt + 3 retries = 4 total
        assert mock_client.messages.create.call_count == 4

    def test_exponential_backoff_delays_are_1s_2s_4s(
        self, adapter, mock_client, sample_image_path
    ):
        # Given — two failures then success → two sleep calls (1s, 2s)
        from anthropic import RateLimitError

        mock_response = MagicMock()
        mock_response.status_code = 429
        rate_limit_err = RateLimitError(
            message="rate limit exceeded",
            response=mock_response,
            body={},
        )
        mock_client.messages.create.side_effect = [
            rate_limit_err,
            rate_limit_err,
            _make_api_response("# Success"),
        ]

        # When
        with patch("time.sleep") as mock_sleep:
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        # Then — delays follow exponential backoff: 1s, 2s
        sleep_durations = [c.args[0] for c in mock_sleep.call_args_list]
        assert sleep_durations == [1, 2]

    def test_all_three_retries_use_correct_delays(
        self, adapter, mock_client, sample_image_path
    ):
        # Given — three failures then success → three sleep calls (1s, 2s, 4s)
        from anthropic import RateLimitError

        mock_response = MagicMock()
        mock_response.status_code = 429
        rate_limit_err = RateLimitError(
            message="rate limit exceeded",
            response=mock_response,
            body={},
        )
        mock_client.messages.create.side_effect = [
            rate_limit_err,
            rate_limit_err,
            rate_limit_err,
            _make_api_response("# Success"),
        ]

        # When
        with patch("time.sleep") as mock_sleep:
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        # Then — delays: 1s, 2s, 4s
        sleep_durations = [c.args[0] for c in mock_sleep.call_args_list]
        assert sleep_durations == [1, 2, 4]

    def test_non_rate_limit_error_is_not_retried(
        self, adapter, mock_client, sample_image_path
    ):
        # Given — generic API error (not 429)
        from anthropic import APIStatusError

        mock_response = MagicMock()
        mock_response.status_code = 500
        api_err = APIStatusError(
            message="internal server error",
            response=mock_response,
            body={},
        )
        mock_client.messages.create.side_effect = api_err

        # When / Then — raises immediately without retry
        with patch("time.sleep") as mock_sleep, pytest.raises(APIStatusError):
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

        assert mock_client.messages.create.call_count == 1
        mock_sleep.assert_not_called()


# ---------------------------------------------------------------------------
# Timeout handling (plan M-4: 60-second timeout)
# ---------------------------------------------------------------------------


class TestClaudeOCRAdapterTimeout:
    def test_api_timeout_error_wrapped_as_ocr_timeout_error(
        self, adapter, mock_client, sample_image_path
    ):
        # APITimeoutError must be re-raised as OCRTimeoutError
        # to preserve Port/Adapter boundary
        from anthropic import APITimeoutError

        mock_client.messages.create.side_effect = APITimeoutError(request=MagicMock())

        # When / Then — vendor exception is wrapped in port-level exception
        with pytest.raises(OCRTimeoutError):
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

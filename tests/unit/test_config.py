"""Tests for config.py — environment configuration and adapter selection.

os.environ is patched directly; no .env file is required.
"""

import importlib
from unittest.mock import patch

import pytest


class TestGetOCRAdapter:
    def test_returns_claude_adapter_when_backend_is_claude(self):
        # Given
        env = {
            "OCR_BACKEND": "claude",
            "ANTHROPIC_API_KEY": "test-key",
            "CLAUDE_MODEL": "claude-opus-4-6",
        }
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            from pdf2md.adapters.claude_ocr_adapter import ClaudeOCRAdapter

            # When
            adapter = config.get_ocr_adapter()

        # Then
        assert isinstance(adapter, ClaudeOCRAdapter)

    def test_returns_tesseract_adapter_when_backend_is_tesseract(self):
        # Given
        env = {"OCR_BACKEND": "tesseract"}
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter

            # When
            adapter = config.get_ocr_adapter()

        # Then
        assert isinstance(adapter, TesseractOCRAdapter)

    def test_raises_value_error_for_unknown_backend(self):
        # Given
        env = {"OCR_BACKEND": "unknown_backend"}
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            # When / Then
            with pytest.raises(ValueError, match="unknown_backend"):
                config.get_ocr_adapter()

    def test_raises_when_ocr_backend_not_set(self):
        # Given — no OCR_BACKEND in environment
        with patch.dict("os.environ", {}, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            # When / Then
            with pytest.raises((ValueError, KeyError)):
                config.get_ocr_adapter()

    def test_raises_when_claude_backend_missing_api_key(self):
        # Given — claude selected but no API key
        env = {
            "OCR_BACKEND": "claude",
            "CLAUDE_MODEL": "claude-opus-4-6",
            # No ANTHROPIC_API_KEY
        }
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            # When / Then — must fail fast, not proceed with empty key
            with pytest.raises((ValueError, KeyError)):
                config.get_ocr_adapter()

    def test_tesseract_lang_from_env_reflected_in_adapter(self):
        # Given
        env = {"OCR_BACKEND": "tesseract", "TESSERACT_LANG": "eng"}
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter

            # When
            adapter = config.get_ocr_adapter()

        # Then — adapter.lang must reflect the env var
        assert isinstance(adapter, TesseractOCRAdapter)
        assert adapter.lang == "eng"

    def test_tesseract_config_from_env_reflected_in_adapter(self):
        # Given
        env = {"OCR_BACKEND": "tesseract", "TESSERACT_CONFIG": "--psm 6"}
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter

            # When
            adapter = config.get_ocr_adapter()

        # Then — adapter.config must reflect the env var
        assert isinstance(adapter, TesseractOCRAdapter)
        assert adapter.config == "--psm 6"

    def test_tesseract_adapter_uses_default_lang_when_env_not_set(self):
        # Given — no TESSERACT_LANG in environment
        env = {"OCR_BACKEND": "tesseract"}
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter

            # When
            adapter = config.get_ocr_adapter()

        # Then — default lang "jpn" must be used
        assert isinstance(adapter, TesseractOCRAdapter)
        assert adapter.lang == "jpn"

    def test_tesseract_adapter_uses_default_config_when_env_not_set(self):
        # Given — no TESSERACT_CONFIG in environment
        env = {"OCR_BACKEND": "tesseract"}
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter

            # When
            adapter = config.get_ocr_adapter()

        # Then — default config "" must be used
        assert isinstance(adapter, TesseractOCRAdapter)
        assert adapter.config == ""

    def test_claude_adapter_uses_model_from_env(self):
        # Given
        env = {
            "OCR_BACKEND": "claude",
            "ANTHROPIC_API_KEY": "test-key",
            "CLAUDE_MODEL": "claude-opus-4-6",
        }
        with patch.dict("os.environ", env, clear=True):
            import pdf2md.config as config

            importlib.reload(config)

            from pdf2md.adapters.claude_ocr_adapter import ClaudeOCRAdapter

            # When
            adapter = config.get_ocr_adapter()

        # Then — adapter was configured with the model from env
        assert isinstance(adapter, ClaudeOCRAdapter)
        assert adapter.model == "claude-opus-4-6"

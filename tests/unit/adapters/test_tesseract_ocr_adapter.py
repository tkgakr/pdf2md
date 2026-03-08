"""Tests for TesseractOCRAdapter in adapters/tesseract_ocr_adapter.py.

pytesseract.image_to_string is mocked — no actual Tesseract invocation.

Key contracts:
- Defaults to lang='jpn'; configurable via constructor parameter
- IMAGE_PLACEHOLDER_N placed at END of page content (not inline)
- N matches image_refs index (0-based), same rule as Claude adapter
"""

from unittest.mock import patch

import pytest

from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter
from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRResult


@pytest.fixture
def adapter():
    return TesseractOCRAdapter()


# ---------------------------------------------------------------------------
# __init__ parameters
# ---------------------------------------------------------------------------


class TestTesseractOCRAdapterInit:
    def test_default_lang_is_jpn(self):
        # Given / When
        adapter = TesseractOCRAdapter()

        # Then
        assert adapter.lang == "jpn"

    def test_default_config_is_empty_string(self):
        # Given / When
        adapter = TesseractOCRAdapter()

        # Then
        assert adapter.config == ""

    def test_custom_lang_is_stored(self):
        # Given / When
        adapter = TesseractOCRAdapter(lang="eng")

        # Then
        assert adapter.lang == "eng"

    def test_custom_config_is_stored(self):
        # Given / When
        adapter = TesseractOCRAdapter(config="--psm 6")

        # Then
        assert adapter.config == "--psm 6"


# ---------------------------------------------------------------------------
# Port interface
# ---------------------------------------------------------------------------


class TestTesseractOCRAdapterPort:
    def test_is_instance_of_ocr_port(self, adapter):
        assert isinstance(adapter, OCRPort)


# ---------------------------------------------------------------------------
# OCR invocation
# ---------------------------------------------------------------------------


class TestTesseractOCRAdapterInvocation:
    def test_calls_tesseract_with_japanese_language(self, adapter, sample_image_path):
        # Given
        with patch(
            "pytesseract.image_to_string", return_value="テスト本文"
        ) as mock_tess:
            # When
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

            # Then — lang='jpn' must be used
            mock_tess.assert_called_once()
            call = mock_tess.call_args
            lang = call.kwargs.get("lang") or (
                call.args[1] if len(call.args) > 1 else None
            )
            assert lang == "jpn"

    def test_calls_tesseract_with_custom_lang(self, sample_image_path):
        # Given — adapter configured with custom lang
        adapter = TesseractOCRAdapter(lang="eng")
        with patch(
            "pytesseract.image_to_string", return_value="text"
        ) as mock_tess:
            # When
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

            # Then — custom lang must be forwarded to pytesseract
            mock_tess.assert_called_once()
            call = mock_tess.call_args
            lang = call.kwargs.get("lang") or (
                call.args[1] if len(call.args) > 1 else None
            )
            assert lang == "eng"

    def test_calls_tesseract_with_custom_config(self, sample_image_path):
        # Given — adapter configured with custom config
        adapter = TesseractOCRAdapter(config="--psm 6")
        with patch(
            "pytesseract.image_to_string", return_value="text"
        ) as mock_tess:
            # When
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

            # Then — custom config must be forwarded to pytesseract
            mock_tess.assert_called_once()
            call = mock_tess.call_args
            config = call.kwargs.get("config")
            if config is None:
                config = call.args[2] if len(call.args) > 2 else None
            assert config == "--psm 6"

    def test_opens_image_from_given_path(self, adapter, sample_image_path):
        # Given
        with patch("pytesseract.image_to_string", return_value="text") as mock_tess:
            # When
            adapter.process_page(sample_image_path, page_number=1, image_refs=[])

            # Then — image was loaded (first arg to image_to_string contains image data)
            mock_tess.assert_called_once()


# ---------------------------------------------------------------------------
# Return value
# ---------------------------------------------------------------------------


class TestTesseractOCRAdapterReturnValue:
    def test_returns_ocr_result(self, adapter, sample_image_path):
        with patch("pytesseract.image_to_string", return_value="content"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=[]
            )
        assert isinstance(result, OCRResult)

    def test_result_page_number_matches_input(self, adapter, sample_image_path):
        with patch("pytesseract.image_to_string", return_value="content"):
            result = adapter.process_page(
                sample_image_path, page_number=5, image_refs=[]
            )
        assert result.page_number == 5

    def test_result_markdown_contains_extracted_text(self, adapter, sample_image_path):
        with patch("pytesseract.image_to_string", return_value="日本語テキスト"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=[]
            )
        assert "日本語テキスト" in result.markdown


# ---------------------------------------------------------------------------
# IMAGE_PLACEHOLDER_N placement (end of page)
# ---------------------------------------------------------------------------


class TestTesseractOCRAdapterPlaceholders:
    def test_no_placeholder_when_no_image_refs(self, adapter, sample_image_path):
        with patch("pytesseract.image_to_string", return_value="text only"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=[]
            )
        assert "IMAGE_PLACEHOLDER" not in result.markdown

    def test_single_placeholder_appended_at_end(self, adapter, sample_image_path):
        # Given — 1 image ref
        ref = ImageRef(
            page_number=1, index=0, file_path="output/doc/images/page01_img01.png"
        )
        with patch("pytesseract.image_to_string", return_value="本文テキスト"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=[ref]
            )

        # Then — placeholder appears AFTER the OCR text
        text_end = result.markdown.rfind("本文テキスト") + len("本文テキスト")
        ph_pos = result.markdown.find("IMAGE_PLACEHOLDER_0")
        assert ph_pos != -1, "IMAGE_PLACEHOLDER_0 not found in markdown"
        assert ph_pos > text_end, "Placeholder must be after main text"

    def test_multiple_placeholders_all_appended_at_end(
        self, adapter, sample_image_path
    ):
        # Given — 2 image refs
        refs = [
            ImageRef(
                page_number=1, index=0, file_path="output/doc/images/page01_img01.png"
            ),
            ImageRef(
                page_number=1, index=1, file_path="output/doc/images/page01_img02.png"
            ),
        ]
        with patch("pytesseract.image_to_string", return_value="本文テキスト"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=refs
            )

        text_end = result.markdown.rfind("本文テキスト") + len("本文テキスト")
        for ph in ["IMAGE_PLACEHOLDER_0", "IMAGE_PLACEHOLDER_1"]:
            ph_pos = result.markdown.find(ph)
            assert ph_pos != -1, f"{ph} not found"
            assert ph_pos > text_end, f"{ph} must be after main text"

    def test_placeholder_index_matches_image_refs_index(
        self, adapter, sample_image_path
    ):
        # Given — 3 image refs: indices 0, 1, 2
        refs = [
            ImageRef(
                page_number=1, index=0, file_path="output/doc/images/page01_img01.png"
            ),
            ImageRef(
                page_number=1, index=1, file_path="output/doc/images/page01_img02.png"
            ),
            ImageRef(
                page_number=1, index=2, file_path="output/doc/images/page01_img03.png"
            ),
        ]
        with patch("pytesseract.image_to_string", return_value="text"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=refs
            )

        assert "IMAGE_PLACEHOLDER_0" in result.markdown
        assert "IMAGE_PLACEHOLDER_1" in result.markdown
        assert "IMAGE_PLACEHOLDER_2" in result.markdown

    def test_placeholder_index_is_zero_based(self, adapter, sample_image_path):
        # Given — only one image ref
        ref = ImageRef(
            page_number=1, index=0, file_path="output/doc/images/page01_img01.png"
        )
        with patch("pytesseract.image_to_string", return_value="text"):
            result = adapter.process_page(
                sample_image_path, page_number=1, image_refs=[ref]
            )

        # Then — first placeholder is IMAGE_PLACEHOLDER_0
        assert "IMAGE_PLACEHOLDER_0" in result.markdown
        assert "IMAGE_PLACEHOLDER_1" not in result.markdown

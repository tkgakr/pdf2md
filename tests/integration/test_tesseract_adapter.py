"""Integration tests for TesseractOCRAdapter — uses real Tesseract process.

Requires Tesseract with Japanese language pack:
    brew install tesseract tesseract-lang

These tests are excluded from the default `uv run pytest` run unless Tesseract
is available on the current machine.
"""

import shutil

import pytest
from PIL import Image, ImageDraw

from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter
from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRResult


def _tesseract_available() -> bool:
    """Return True if tesseract binary is on PATH and responds."""
    if shutil.which("tesseract") is None:
        return False
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _tesseract_available(),
    reason="Tesseract not installed",
)


@pytest.fixture
def adapter():
    return TesseractOCRAdapter()


@pytest.fixture
def white_image_path(tmp_path) -> str:
    """400×100 white image — blank page (Tesseract returns empty or whitespace)."""
    img = Image.new("RGB", (400, 100), color="white")
    path = tmp_path / "blank.png"
    img.save(str(path))
    return str(path)


@pytest.fixture
def ascii_text_image_path(tmp_path) -> str:
    """Image containing simple ASCII text for basic OCR verification."""
    img = Image.new("RGB", (400, 100), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((10, 10), "Hello World", fill="black")
    path = tmp_path / "ascii_text.png"
    img.save(str(path))
    return str(path)


# ---------------------------------------------------------------------------
# Port interface
# ---------------------------------------------------------------------------


class TestTesseractAdapterIntegrationPort:
    def test_is_instance_of_ocr_port(self, adapter):
        assert isinstance(adapter, OCRPort)


# ---------------------------------------------------------------------------
# Real OCR execution
# ---------------------------------------------------------------------------


class TestTesseractAdapterIntegrationOCR:
    def test_returns_ocr_result_for_blank_page(self, adapter, white_image_path):
        # Given / When
        result = adapter.process_page(white_image_path, page_number=1, image_refs=[])

        # Then — even a blank page returns a valid OCRResult
        assert isinstance(result, OCRResult)
        assert result.page_number == 1
        assert isinstance(result.markdown, str)

    def test_returns_non_none_markdown_for_blank_page(self, adapter, white_image_path):
        result = adapter.process_page(white_image_path, page_number=1, image_refs=[])
        # Blank pages should return empty string, not None
        assert result.markdown is not None

    def test_page_number_preserved_in_result(self, adapter, white_image_path):
        result = adapter.process_page(white_image_path, page_number=3, image_refs=[])
        assert result.page_number == 3


# ---------------------------------------------------------------------------
# Placeholder appended at end when image_refs provided
# ---------------------------------------------------------------------------


class TestTesseractAdapterIntegrationPlaceholders:
    def test_placeholder_appended_when_image_refs_given(
        self, adapter, white_image_path
    ):
        # Given
        ref = ImageRef(
            page_number=1, index=0, file_path="output/doc/images/page01_img01.png"
        )

        # When
        result = adapter.process_page(white_image_path, page_number=1, image_refs=[ref])

        # Then
        assert "IMAGE_PLACEHOLDER_0" in result.markdown

    def test_no_placeholder_without_image_refs(self, adapter, white_image_path):
        result = adapter.process_page(white_image_path, page_number=1, image_refs=[])
        assert "IMAGE_PLACEHOLDER" not in result.markdown


# ---------------------------------------------------------------------------
# Custom lang / config propagation to Tesseract
# ---------------------------------------------------------------------------


class TestTesseractAdapterIntegrationCustomOptions:
    def test_custom_lang_accepted_by_tesseract(self, white_image_path):
        # Given — adapter with English language (widely available)
        adapter = TesseractOCRAdapter(lang="eng")

        # When — real Tesseract invocation with custom lang
        result = adapter.process_page(white_image_path, page_number=1, image_refs=[])

        # Then — OCRResult is returned without error
        assert isinstance(result, OCRResult)
        assert result.page_number == 1

    def test_custom_config_accepted_by_tesseract(self, white_image_path):
        # Given — adapter with --psm 6 config (single uniform block)
        adapter = TesseractOCRAdapter(config="--psm 6")

        # When — real Tesseract invocation with custom config
        result = adapter.process_page(white_image_path, page_number=1, image_refs=[])

        # Then — OCRResult is returned without error
        assert isinstance(result, OCRResult)
        assert result.page_number == 1

    def test_lang_and_config_combined(self, white_image_path):
        # Given — adapter with both lang and config specified
        adapter = TesseractOCRAdapter(lang="eng", config="--psm 6 --oem 3")

        # When
        result = adapter.process_page(white_image_path, page_number=1, image_refs=[])

        # Then — no error, valid result
        assert isinstance(result, OCRResult)

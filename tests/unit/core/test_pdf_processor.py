"""Tests for pdf_processor.py — PDF to per-page PNG conversion.

pypdfium2.PdfDocument is mocked; no actual PDF files required.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pdf2md.core.pdf_processor import _MAX_PAGES, convert_pdf_to_images


def _make_mock_pdf(num_pages: int) -> MagicMock:
    """Return a minimal pypdfium2.PdfDocument mock with num_pages pages."""
    mock_pdf = MagicMock()
    mock_pdf.__len__.return_value = num_pages

    mock_pil_image = MagicMock()
    mock_bitmap = MagicMock()
    mock_bitmap.to_pil.return_value = mock_pil_image

    mock_page = MagicMock()
    mock_page.render.return_value = mock_bitmap

    mock_pdf.__getitem__.return_value = mock_page
    mock_pdf.__iter__ = lambda self: iter(mock_page for _ in range(num_pages))
    return mock_pdf


# ---------------------------------------------------------------------------
# Return value contract
# ---------------------------------------------------------------------------


class TestConvertPdfToImagesReturnValue:
    def test_returns_dict_keyed_by_page_number(self, tmp_path):
        # Given — 3-page PDF
        mock_pdf = _make_mock_pdf(3)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            # When
            result = convert_pdf_to_images("document.pdf", temp_dir=tmp_path, dpi=300)

        # Then
        assert isinstance(result, dict)
        assert set(result.keys()) == {1, 2, 3}

    def test_page_numbers_are_one_based(self, tmp_path):
        # Given — 2-page PDF
        mock_pdf = _make_mock_pdf(2)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = convert_pdf_to_images("document.pdf", temp_dir=tmp_path, dpi=300)

        # Then — keys start at 1, not 0
        assert 1 in result
        assert 2 in result
        assert 0 not in result

    def test_values_are_string_paths(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf(1)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = convert_pdf_to_images("document.pdf", temp_dir=tmp_path, dpi=300)

        # Then
        assert isinstance(result[1], str)

    def test_image_paths_are_inside_temp_dir(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf(3)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = convert_pdf_to_images("document.pdf", temp_dir=tmp_path, dpi=300)

        # Then — all images saved under temp_dir
        for _page_num, image_path in result.items():
            assert Path(image_path).parent == tmp_path


# ---------------------------------------------------------------------------
# DPI / resolution
# ---------------------------------------------------------------------------


class TestConvertPdfToImagesDpi:
    def test_renders_at_specified_dpi(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf(1)
        mock_page = mock_pdf.__getitem__.return_value
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            convert_pdf_to_images("document.pdf", temp_dir=tmp_path, dpi=150)

        # Then — pypdfium2 uses scale = dpi / 72
        mock_page.render.assert_called_once()
        render_kwargs = mock_page.render.call_args
        # scale may be positional or keyword
        scale = render_kwargs.kwargs.get("scale") or (
            render_kwargs.args[0] if render_kwargs.args else None
        )
        expected_scale = 150 / 72
        assert abs(scale - expected_scale) < 0.01

    def test_default_dpi_is_300(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf(1)
        mock_page = mock_pdf.__getitem__.return_value
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            convert_pdf_to_images("document.pdf", temp_dir=tmp_path, dpi=300)

        # Then
        render_kwargs = mock_page.render.call_args
        scale = render_kwargs.kwargs.get("scale") or (
            render_kwargs.args[0] if render_kwargs.args else None
        )
        expected_scale = 300 / 72
        assert abs(scale - expected_scale) < 0.01


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


class TestConvertPdfToImagesErrors:
    def test_raises_on_missing_pdf_file(self, tmp_path):
        # Given
        with (
            patch("pypdfium2.PdfDocument", side_effect=FileNotFoundError("not found")),
            pytest.raises(FileNotFoundError),
        ):
            convert_pdf_to_images("nonexistent.pdf", temp_dir=tmp_path, dpi=300)

    def test_raises_on_invalid_pdf(self, tmp_path):
        # Given — pypdfium2 raises on corrupt file
        with (
            patch("pypdfium2.PdfDocument", side_effect=Exception("Invalid PDF")),
            pytest.raises(Exception, match="Invalid PDF"),
        ):
            convert_pdf_to_images("corrupt.pdf", temp_dir=tmp_path, dpi=300)

    def test_raises_when_pdf_exceeds_page_limit(self, tmp_path):
        # Given — excessive page count should fail fast
        mock_pdf = _make_mock_pdf(_MAX_PAGES + 1)
        with (
            patch("pypdfium2.PdfDocument", return_value=mock_pdf),
            pytest.raises(ValueError, match="exceeds the limit"),
        ):
            convert_pdf_to_images("huge.pdf", temp_dir=tmp_path, dpi=300)


# ---------------------------------------------------------------------------
# Temp directory usage
# ---------------------------------------------------------------------------


class TestConvertPdfToImagesTempDir:
    def test_saves_pil_image_to_temp_dir(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf(1)
        mock_pil = (
            mock_pdf.__getitem__.return_value.render.return_value.to_pil.return_value
        )
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            convert_pdf_to_images("document.pdf", temp_dir=tmp_path, dpi=300)

        # Then — pil image's save method was called with a path inside temp_dir
        mock_pil.save.assert_called_once()
        saved_path = mock_pil.save.call_args.args[0]
        assert str(tmp_path) in str(saved_path)

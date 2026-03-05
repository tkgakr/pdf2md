"""Tests for image_extractor.py — embedded image extraction from PDF.

pypdfium2.PdfDocument is mocked; no actual PDF files required.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

from pdf2md.core.image_extractor import extract_images
from pdf2md.ports.ocr_port import ImageRef

# pypdfium2 page object type constant for images
_FPDF_PAGEOBJ_IMAGE = 1


def _make_mock_image_object() -> MagicMock:
    """Return a mock pypdfium2 page object that looks like an image."""
    obj = MagicMock()
    obj.type = _FPDF_PAGEOBJ_IMAGE
    obj.get_bitmap.return_value = MagicMock()
    return obj


def _make_mock_pdf_with_images(images_by_page: dict[int, int]) -> MagicMock:
    """
    images_by_page: {1-based page_number: count_of_images}
    Returns a mock PdfDocument.
    """
    num_pages = max(images_by_page.keys()) if images_by_page else 0
    mock_pdf = MagicMock()
    mock_pdf.__len__.return_value = num_pages

    def getitem(idx):
        # idx is 0-based in pypdfium2
        page_number = idx + 1
        count = images_by_page.get(page_number, 0)
        mock_page = MagicMock()
        mock_page.get_objects.return_value = [
            _make_mock_image_object() for _ in range(count)
        ]
        return mock_page

    mock_pdf.__getitem__.side_effect = getitem
    return mock_pdf


# ---------------------------------------------------------------------------
# Return type and basic contract
# ---------------------------------------------------------------------------


class TestExtractImagesReturnType:
    def test_returns_list(self, tmp_path):
        # Given — 1 page, 1 image
        mock_pdf = _make_mock_pdf_with_images({1: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert isinstance(result, list)

    def test_returns_image_ref_instances(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf_with_images({1: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert all(isinstance(r, ImageRef) for r in result)

    def test_returns_empty_list_when_no_embedded_images(self, tmp_path):
        # Given — 2 pages, no images
        mock_pdf = _make_mock_pdf_with_images({1: 0, 2: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert result == []


# ---------------------------------------------------------------------------
# Image count
# ---------------------------------------------------------------------------


class TestExtractImagesCount:
    def test_extracts_all_images_from_single_page(self, tmp_path):
        # Given — 1 page with 3 images
        mock_pdf = _make_mock_pdf_with_images({1: 3})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert len(result) == 3

    def test_extracts_images_across_multiple_pages(self, tmp_path):
        # Given — page 1 has 2 images, page 3 has 1 image
        mock_pdf = _make_mock_pdf_with_images({1: 2, 2: 0, 3: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert len(result) == 3


# ---------------------------------------------------------------------------
# ImageRef fields
# ---------------------------------------------------------------------------


class TestExtractImagesImageRefFields:
    def test_page_number_is_one_based(self, tmp_path):
        # Given — image on first page (pypdfium2 index 0)
        mock_pdf = _make_mock_pdf_with_images({1: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert result[0].page_number == 1

    def test_index_is_zero_based_within_page(self, tmp_path):
        # Given — 2 images on page 1
        mock_pdf = _make_mock_pdf_with_images({1: 2})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        indices = sorted(r.index for r in result)
        assert indices == [0, 1]

    def test_file_path_follows_naming_convention(self, tmp_path):
        # Given — image on page 3 (second image)
        mock_pdf = _make_mock_pdf_with_images({1: 0, 2: 0, 3: 2})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        file_names = {Path(r.file_path).name for r in result}
        # page 3, first and second image
        assert "page03_img01.png" in file_names
        assert "page03_img02.png" in file_names

    def test_file_path_is_relative_images_prefix(self, tmp_path):
        # file_path must be "images/pageXX_imgYY.png" — relative path for Markdown use
        mock_pdf = _make_mock_pdf_with_images({1: 1})
        output_dir = tmp_path / "output" / "my_report"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert result[0].file_path == "images/page01_img01.png"

    def test_file_path_contains_images_subdirectory(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf_with_images({1: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert "images" in result[0].file_path

    def test_page_number_in_file_path_matches_image_ref_page_number(self, tmp_path):
        # Given — image on page 5
        mock_pdf = _make_mock_pdf_with_images({1: 0, 2: 0, 3: 0, 4: 0, 5: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        assert result[0].page_number == 5
        assert "page05" in result[0].file_path

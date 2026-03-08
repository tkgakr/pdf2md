"""Tests for image_extractor.py — embedded image extraction from PDF.

pypdfium2.PdfDocument is mocked; no actual PDF files required.
"""

import re
from pathlib import Path
from unittest.mock import MagicMock, patch

from pdf2md.core.image_extractor import extract_images
from pdf2md.ports.ocr_port import ImageRef

# pypdfium2 page object type constant for images
# FPDF_PAGEOBJ_TEXT = 1, FPDF_PAGEOBJ_PATH = 2, FPDF_PAGEOBJ_IMAGE = 3
_FPDF_PAGEOBJ_IMAGE = 3


def _make_mock_image_object() -> MagicMock:
    """Return a mock pypdfium2 page object that looks like an image."""
    obj = MagicMock()
    obj.type = _FPDF_PAGEOBJ_IMAGE
    obj.get_bitmap.return_value = MagicMock()
    return obj


def _make_mock_non_image_object(obj_type: int = 1) -> MagicMock:
    """Return a mock pypdfium2 page object that is NOT an image (e.g. text, type=1)."""
    obj = MagicMock()
    obj.type = obj_type
    return obj


def _make_mock_page(image_count: int) -> MagicMock:
    """Return a mock pypdfium2 page with the given number of image objects.

    Also supports render() for fallback rendering.
    """
    mock_page = MagicMock()
    mock_page.get_objects.return_value = [
        _make_mock_image_object() for _ in range(image_count)
    ]
    mock_bitmap = MagicMock()
    mock_bitmap.to_pil.return_value = MagicMock()
    mock_page.render.return_value = mock_bitmap
    return mock_page


def _make_mock_page_with_mixed_objects(
    image_count: int, non_image_count: int
) -> MagicMock:
    """Return a mock page containing both image and non-image page objects."""
    mock_page = MagicMock()
    objects = [_make_mock_image_object() for _ in range(image_count)] + [
        _make_mock_non_image_object(obj_type=1) for _ in range(non_image_count)
    ]
    mock_page.get_objects.return_value = objects
    mock_bitmap = MagicMock()
    mock_bitmap.to_pil.return_value = MagicMock()
    mock_page.render.return_value = mock_bitmap
    return mock_page


def _make_mock_pdf_with_images(images_by_page: dict[int, int]) -> MagicMock:
    """
    images_by_page: {1-based page_number: count_of_images}
    Returns a mock PdfDocument.

    Pages are cached so the same mock object is returned for repeated access
    to the same index — required for post-call assertion on page.render().
    """
    num_pages = max(images_by_page.keys()) if images_by_page else 0
    mock_pdf = MagicMock()
    mock_pdf.__len__.return_value = num_pages

    _pages: dict[int, MagicMock] = {}

    def getitem(idx):
        # idx is 0-based in pypdfium2; cache pages so asserts work post-call
        if idx not in _pages:
            page_number = idx + 1
            count = images_by_page.get(page_number, 0)
            _pages[idx] = _make_mock_page(count)
        return _pages[idx]

    mock_pdf.__getitem__.side_effect = getitem
    # context-manager support: `with PdfDocument(...) as pdf` must yield the same object
    mock_pdf.__enter__ = lambda s: s
    mock_pdf.__exit__ = MagicMock(return_value=False)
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

    def test_returns_fallback_refs_when_no_embedded_images(self, tmp_path):
        # Given — 2 pages, no embedded image objects
        # When no embedded images exist, fallback renders each page as an image
        mock_pdf = _make_mock_pdf_with_images({1: 0, 2: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)
        # Fallback creates one ref per page (index 0)
        assert len(result) == 2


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
        # page 1: 2 embedded, page 2: 0 embedded → 1 fallback, page 3: 1 embedded
        assert len(result) == 4

    def test_non_image_objects_are_filtered_out(self, tmp_path):
        # Regression: type != 3 objects (e.g. text type=1) must be skipped.
        # Given — page has 2 text objects (type=1) and 1 image object (type=3)
        mixed_page = _make_mock_page_with_mixed_objects(image_count=1, non_image_count=2)
        num_pages = 1
        mock_pdf = MagicMock()
        mock_pdf.__len__.return_value = num_pages
        mock_pdf.__getitem__.return_value = mixed_page
        mock_pdf.__enter__ = lambda s: s
        mock_pdf.__exit__ = MagicMock(return_value=False)

        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        # Only 1 image object should produce a ref; text objects must be ignored
        assert len(result) == 1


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
        file_names = {Path(r.file_path).name for r in result if r.page_number == 3}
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
        page5_refs = [r for r in result if r.page_number == 5]
        assert len(page5_refs) == 1
        assert "page05" in page5_refs[0].file_path


# ---------------------------------------------------------------------------
# Fallback rendering — pages with no embedded image objects
# ---------------------------------------------------------------------------


class TestExtractImagesFallbackRendering:
    def test_fallback_ref_created_when_page_has_no_embedded_image_objects(
        self, tmp_path
    ):
        # Given — scan PDF: page 1 has 0 embedded image objects (entire page is raster)
        mock_pdf = _make_mock_pdf_with_images({1: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        # When
        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        # Then — one fallback ref for page 1
        assert len(result) == 1
        assert result[0].page_number == 1

    def test_fallback_ref_index_is_zero(self, tmp_path):
        # Given — no embedded images on page 1 → fallback ref must have index=0
        mock_pdf = _make_mock_pdf_with_images({1: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        assert result[0].index == 0

    def test_fallback_ref_file_path_follows_naming_convention(self, tmp_path):
        # Given
        mock_pdf = _make_mock_pdf_with_images({1: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        # Fallback file_path uses same convention: images/pageXX_img01.png
        assert result[0].file_path == "images/page01_img01.png"

    def test_fallback_ref_page_number_is_correct(self, tmp_path):
        # Given — 3 pages, page 2 has no embedded images
        mock_pdf = _make_mock_pdf_with_images({1: 1, 2: 0, 3: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        fallback_refs = [r for r in result if r.page_number == 2]
        assert len(fallback_refs) == 1
        assert fallback_refs[0].page_number == 2

    def test_embedded_images_take_priority_no_fallback(self, tmp_path):
        # Given — page 1 has 2 embedded images → NO fallback should be added
        mock_pdf = _make_mock_pdf_with_images({1: 2})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        # Only 2 refs (the embedded ones), not 3 (2 embedded + 1 fallback)
        assert len(result) == 2

    def test_page_render_called_for_pages_without_embedded_images(self, tmp_path):
        # Given — page 1 has 0 embedded images → fallback must call page.render()
        mock_pdf = _make_mock_pdf_with_images({1: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            extract_images("document.pdf", output_dir=output_dir)

        # The mock page (index 0) must have render() called once
        mock_page = mock_pdf[0]
        mock_page.render.assert_called_once()

    def test_page_render_not_called_when_embedded_images_exist(self, tmp_path):
        # Given — page 1 has 1 embedded image → render() should NOT be called
        mock_pdf = _make_mock_pdf_with_images({1: 1})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            extract_images("document.pdf", output_dir=output_dir)

        mock_page = mock_pdf[0]
        mock_page.render.assert_not_called()

    def test_mixed_pdf_page_without_images_gets_fallback(self, tmp_path):
        # Given — page 1 has 1 embedded image, page 2 has 0 embedded images
        mock_pdf = _make_mock_pdf_with_images({1: 1, 2: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        # page 1: 1 embedded ref, page 2: 1 fallback ref → total 2
        assert len(result) == 2
        page1_refs = [r for r in result if r.page_number == 1]
        page2_refs = [r for r in result if r.page_number == 2]
        assert len(page1_refs) == 1
        assert len(page2_refs) == 1
        assert page2_refs[0].file_path == "images/page02_img01.png"

    def test_images_subdir_consistent_between_disk_path_and_file_path_ref(
        self, tmp_path
    ):
        # Regression (dry-violation): _IMAGES_SUBDIR must be used for both the
        # directory created on disk and the file_path prefix in ImageRef.
        # If the constant is split into separate literals, this test will catch it.
        mock_pdf = _make_mock_pdf_with_images({1: 1, 2: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        # Both embedded ref (page 1) and fallback ref (page 2) must share the same subdir
        subdir_name = Path(result[0].file_path).parts[0]
        for ref in result:
            assert Path(ref.file_path).parts[0] == subdir_name
        # The subdir must exist on disk under output_dir
        assert (output_dir / subdir_name).is_dir()

    def test_embedded_and_fallback_filenames_share_same_format(self, tmp_path):
        # Regression (ARCH-003 / dry-violation): _make_image_filename() must be the
        # single source of truth for the naming convention.  If the two code paths
        # ever diverge (e.g. one hard-codes the format separately), the filename
        # patterns will differ and this test will catch it.
        # page 1: 1 embedded image → pageXX_imgYY.png; page 2: 0 → fallback img01
        mock_pdf = _make_mock_pdf_with_images({1: 1, 2: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            result = extract_images("document.pdf", output_dir=output_dir)

        embedded_ref = next(r for r in result if r.page_number == 1)
        fallback_ref = next(r for r in result if r.page_number == 2)

        # Both must follow "pageXX_imgYY.png" with zero-padded two-digit numbers
        pattern = re.compile(r"images/page\d{2}_img\d{2}\.png$")
        assert pattern.match(embedded_ref.file_path), (
            f"Embedded file_path '{embedded_ref.file_path}' does not match pattern"
        )
        assert pattern.match(fallback_ref.file_path), (
            f"Fallback file_path '{fallback_ref.file_path}' does not match pattern"
        )

    def test_fallback_renders_with_scale_argument(self, tmp_path):
        # Given — fallback rendering must pass a scale parameter (not bare render())
        mock_pdf = _make_mock_pdf_with_images({1: 0})
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)

        with patch("pypdfium2.PdfDocument", return_value=mock_pdf):
            extract_images("document.pdf", output_dir=output_dir)

        mock_page = mock_pdf[0]
        # render() must have been called with keyword 'scale'
        mock_page.render.assert_called_once()
        call_args = mock_page.render.call_args
        assert "scale" in call_args.kwargs
        assert call_args.kwargs["scale"] > 0

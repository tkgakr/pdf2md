"""Tests for Converter in core/converter.py.

Verifies:
- image_refs filtered by page_number before passing to process_page (plan H-3)
- pages joined with --- separator (plan M-1)
- IMAGE_PLACEHOLDER_N replaced with relative image paths (plan H-3)
- markdown saved to correct output file
- pages skipped on OCR timeout (plan R-003)
"""

from unittest.mock import MagicMock

import pytest

from pdf2md.core.converter import Converter
from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRResult, OCRTimeoutError


@pytest.fixture
def mock_ocr():
    return MagicMock(spec=OCRPort)


# ---------------------------------------------------------------------------
# Page ordering
# ---------------------------------------------------------------------------


class TestConverterPageOrdering:
    def test_processes_pages_in_ascending_order(self, mock_ocr, tmp_path):
        # Given — pages provided as unordered dict
        mock_ocr.process_page.side_effect = [
            OCRResult(page_number=1, markdown="Page 1"),
            OCRResult(page_number=2, markdown="Page 2"),
            OCRResult(page_number=3, markdown="Page 3"),
        ]
        converter = Converter(mock_ocr)
        page_image_paths = {
            3: str(tmp_path / "page03.png"),
            1: str(tmp_path / "page01.png"),
            2: str(tmp_path / "page02.png"),
        }

        # When
        converter.combine_pages(page_image_paths, image_refs=[])

        # Then — page_number args in call order must be 1, 2, 3
        page_numbers = [
            c.kwargs["page_number"] for c in mock_ocr.process_page.call_args_list
        ]
        assert page_numbers == [1, 2, 3]

    def test_result_text_appears_in_page_order(self, mock_ocr):
        # Given
        mock_ocr.process_page.side_effect = [
            OCRResult(page_number=1, markdown="FIRST"),
            OCRResult(page_number=2, markdown="SECOND"),
            OCRResult(page_number=3, markdown="THIRD"),
        ]
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({3: "", 1: "", 2: ""}, image_refs=[])

        # Then
        assert result.index("FIRST") < result.index("SECOND") < result.index("THIRD")


# ---------------------------------------------------------------------------
# image_refs filtering
# ---------------------------------------------------------------------------


class TestConverterImageRefFiltering:
    def test_passes_only_current_page_refs_to_process_page(self, mock_ocr, tmp_path):
        # Given — three refs across three pages; only page 2 is being processed
        ref1 = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        ref2 = ImageRef(page_number=2, index=0, file_path="images/page02_img01.png")
        ref3 = ImageRef(page_number=3, index=0, file_path="images/page03_img01.png")
        mock_ocr.process_page.return_value = OCRResult(page_number=2, markdown="")
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages(
            {2: str(tmp_path / "page02.png")},
            image_refs=[ref1, ref2, ref3],
        )

        # Then
        call_kwargs = mock_ocr.process_page.call_args.kwargs
        assert call_kwargs["image_refs"] == [ref2]

    def test_passes_empty_list_when_page_has_no_embedded_images(
        self, mock_ocr, tmp_path
    ):
        # Given — all refs belong to page 2, page 1 has none
        ref = ImageRef(page_number=2, index=0, file_path="images/page02_img01.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="no images"
        )
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages(
            {1: str(tmp_path / "page01.png")},
            image_refs=[ref],
        )

        # Then
        call_kwargs = mock_ocr.process_page.call_args.kwargs
        assert call_kwargs["image_refs"] == []

    def test_passes_all_images_for_page_when_multiple_exist(self, mock_ocr, tmp_path):
        # Given — page 1 has 2 images, page 2 has 1
        ref1a = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        ref1b = ImageRef(page_number=1, index=1, file_path="images/page01_img02.png")
        ref2 = ImageRef(page_number=2, index=0, file_path="images/page02_img01.png")
        mock_ocr.process_page.return_value = OCRResult(page_number=1, markdown="")
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages(
            {1: str(tmp_path / "page01.png")},
            image_refs=[ref1a, ref1b, ref2],
        )

        # Then
        call_kwargs = mock_ocr.process_page.call_args.kwargs
        assert call_kwargs["image_refs"] == [ref1a, ref1b]

    def test_image_path_passed_to_process_page_matches_page_number(
        self, mock_ocr, tmp_path
    ):
        # Given
        mock_ocr.process_page.return_value = OCRResult(page_number=2, markdown="")
        converter = Converter(mock_ocr)
        expected_path = str(tmp_path / "page02.png")

        # When
        converter.combine_pages({2: expected_path}, image_refs=[])

        # Then
        call_kwargs = mock_ocr.process_page.call_args.kwargs
        assert call_kwargs["image_path"] == expected_path
        assert call_kwargs["page_number"] == 2


# ---------------------------------------------------------------------------
# Page joining with --- separator
# ---------------------------------------------------------------------------


class TestConverterPageJoining:
    def test_single_page_has_no_separator(self, mock_ocr):
        # Given
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="# Title\n\n本文"
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: ""}, image_refs=[])

        # Then
        assert "---" not in result
        assert result == "# Title\n\n本文"

    def test_two_pages_joined_with_horizontal_rule(self, mock_ocr):
        # Given
        mock_ocr.process_page.side_effect = [
            OCRResult(page_number=1, markdown="# Page 1"),
            OCRResult(page_number=2, markdown="# Page 2"),
        ]
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: "", 2: ""}, image_refs=[])

        # Then
        assert result == "# Page 1\n\n---\n\n# Page 2"

    def test_three_pages_have_exactly_two_separators(self, mock_ocr):
        # Given
        mock_ocr.process_page.side_effect = [
            OCRResult(page_number=i, markdown=f"Page {i}") for i in range(1, 4)
        ]
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: "", 2: "", 3: ""}, image_refs=[])

        # Then
        assert result == "Page 1\n\n---\n\nPage 2\n\n---\n\nPage 3"
        assert result.count("---") == 2

    def test_separator_is_inserted_by_converter_not_ocr(self, mock_ocr):
        # OCR output must NOT contain --- ; converter adds it
        mock_ocr.process_page.side_effect = [
            OCRResult(page_number=1, markdown="Content A"),
            OCRResult(page_number=2, markdown="Content B"),
        ]
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: "", 2: ""}, image_refs=[])

        # Then — exactly one separator between the two pages
        assert result == "Content A\n\n---\n\nContent B"


# ---------------------------------------------------------------------------
# IMAGE_PLACEHOLDER_N replacement
# ---------------------------------------------------------------------------


class TestConverterPlaceholderReplacement:
    def test_replaces_placeholder_0_with_relative_path(self, mock_ocr):
        # Given
        ref = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="![図](IMAGE_PLACEHOLDER_0)"
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: ""}, image_refs=[ref])

        # Then
        assert result == "![図](images/page01_img01.png)"

    def test_replaces_multiple_placeholders_on_same_page(self, mock_ocr):
        # Given
        ref0 = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        ref1 = ImageRef(page_number=1, index=1, file_path="images/page01_img02.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1,
            markdown="![A](IMAGE_PLACEHOLDER_0)\n\n![B](IMAGE_PLACEHOLDER_1)",
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: ""}, image_refs=[ref0, ref1])

        # Then
        assert "images/page01_img01.png" in result
        assert "images/page01_img02.png" in result
        assert "IMAGE_PLACEHOLDER" not in result

    def test_placeholder_index_resets_per_page(self, mock_ocr):
        # Given — both pages have IMAGE_PLACEHOLDER_0 but map to different images
        page1_ref = ImageRef(
            page_number=1, index=0, file_path="images/page01_img01.png"
        )
        page2_ref = ImageRef(
            page_number=2, index=0, file_path="images/page02_img01.png"
        )
        mock_ocr.process_page.side_effect = [
            OCRResult(page_number=1, markdown="![A](IMAGE_PLACEHOLDER_0)"),
            OCRResult(page_number=2, markdown="![B](IMAGE_PLACEHOLDER_0)"),
        ]
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages(
            {1: "", 2: ""},
            image_refs=[page1_ref, page2_ref],
        )

        # Then — each page's placeholder resolved to its own image
        assert "images/page01_img01.png" in result
        assert "images/page02_img01.png" in result

    def test_replaced_path_is_relative_not_absolute_or_full_output_path(self, mock_ocr):
        # Given
        ref = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="![図](IMAGE_PLACEHOLDER_0)"
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: ""}, image_refs=[ref])

        # Then — markdown references relative path (images/...), not full output path
        assert result == "![図](images/page01_img01.png)"
        assert "output" not in result

    def test_no_change_when_no_placeholders_in_markdown(self, mock_ocr):
        # Given
        ref = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="# No images here"
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: ""}, image_refs=[ref])

        # Then
        assert result == "# No images here"

    def test_placeholder_replaced_correctly_for_page3_img2(self, mock_ocr):
        # Verify two-digit padding in naming
        ref = ImageRef(page_number=3, index=1, file_path="images/page03_img02.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=3, markdown="![図](IMAGE_PLACEHOLDER_1)"
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({3: ""}, image_refs=[ref])

        # Then
        assert "images/page03_img02.png" in result


# ---------------------------------------------------------------------------
# File output
# ---------------------------------------------------------------------------


class TestConverterFileOutput:
    def test_saves_markdown_to_file_stem_md(self, mock_ocr, tmp_path):
        # Given
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        converter = Converter(mock_ocr)

        # When
        converter.save(markdown="# Title", output_dir=output_dir, file_stem="doc")

        # Then
        output_file = output_dir / "doc.md"
        assert output_file.exists()
        assert output_file.read_text(encoding="utf-8") == "# Title"

    def test_saves_with_utf8_encoding(self, mock_ocr, tmp_path):
        # Given
        japanese_content = (
            "# 日本語\n\n本文テスト\n\n| 列1 | 列2 |\n|---|---|\n| 値A | 値B |"
        )
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        converter = Converter(mock_ocr)

        # When
        converter.save(
            markdown=japanese_content, output_dir=output_dir, file_stem="doc"
        )

        # Then
        output_file = output_dir / "doc.md"
        assert output_file.read_text(encoding="utf-8") == japanese_content

    def test_overwrites_existing_file_without_confirmation(self, mock_ocr, tmp_path):
        # Given — existing file with stale content
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        output_file = output_dir / "doc.md"
        output_file.write_text("old content", encoding="utf-8")
        converter = Converter(mock_ocr)

        # When
        converter.save(markdown="new content", output_dir=output_dir, file_stem="doc")

        # Then
        assert output_file.read_text(encoding="utf-8") == "new content"

    def test_returns_path_to_saved_file(self, mock_ocr, tmp_path):
        # Given
        output_dir = tmp_path / "output" / "doc"
        output_dir.mkdir(parents=True)
        converter = Converter(mock_ocr)

        # When
        result = converter.save(
            markdown="content", output_dir=output_dir, file_stem="doc"
        )

        # Then
        assert result == output_dir / "doc.md"


# ---------------------------------------------------------------------------
# Timeout handling (R-003: API timeout → skip page with warning)
# ---------------------------------------------------------------------------


class TestConverterTimeoutHandling:
    def test_skips_timed_out_page_and_continues(self, mock_ocr):
        # Given — page 1 times out, page 2 succeeds
        mock_ocr.process_page.side_effect = [
            OCRTimeoutError("timeout"),
            OCRResult(page_number=2, markdown="Page 2 content"),
        ]
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: "", 2: ""}, image_refs=[])

        # Then — page 1 is absent, page 2 content is present
        assert result == "Page 2 content"

    def test_prints_warning_with_page_number_on_timeout(self, mock_ocr, capsys):
        # Given
        mock_ocr.process_page.side_effect = [
            OCRTimeoutError("timeout"),
            OCRResult(page_number=2, markdown="Page 2"),
        ]
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages({1: "", 2: ""}, image_refs=[])

        # Then — warning to stderr mentions the skipped page number
        captured = capsys.readouterr()
        assert "1" in captured.err
        assert "timeout" in captured.err.lower()

    def test_all_pages_timeout_returns_empty_string(self, mock_ocr):
        # Given — every page times out
        mock_ocr.process_page.side_effect = OCRTimeoutError("timeout")
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: "", 2: ""}, image_refs=[])

        # Then — no content, no separator
        assert result == ""

    def test_middle_page_timeout_skipped_others_joined(self, mock_ocr):
        # Given — page 2 of 3 times out
        mock_ocr.process_page.side_effect = [
            OCRResult(page_number=1, markdown="Page 1"),
            OCRTimeoutError("timeout"),
            OCRResult(page_number=3, markdown="Page 3"),
        ]
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: "", 2: "", 3: ""}, image_refs=[])

        # Then — page 1 and page 3 joined with separator, page 2 absent
        assert result == "Page 1\n\n---\n\nPage 3"


# ---------------------------------------------------------------------------
# Placeholder mismatch warnings (SPEC §4, §7)
# ---------------------------------------------------------------------------


class TestConverterPlaceholderMismatchWarning:
    def test_prints_warning_to_stderr_when_placeholder_has_no_matching_ref(
        self, mock_ocr, capsys
    ):
        # Given — OCR returns a placeholder but image_refs is empty
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="![図](IMAGE_PLACEHOLDER_0)"
        )
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages({1: ""}, image_refs=[])

        # Then — warning to stderr mentions the unmatched placeholder
        captured = capsys.readouterr()
        assert "IMAGE_PLACEHOLDER_0" in captured.err

    def test_prints_warning_for_each_unmatched_placeholder(self, mock_ocr, capsys):
        # Given — two placeholders, no refs
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1,
            markdown="![A](IMAGE_PLACEHOLDER_0)\n\n![B](IMAGE_PLACEHOLDER_1)",
        )
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages({1: ""}, image_refs=[])

        # Then — both unmatched placeholders are reported
        captured = capsys.readouterr()
        assert "IMAGE_PLACEHOLDER_0" in captured.err
        assert "IMAGE_PLACEHOLDER_1" in captured.err

    def test_no_warning_when_all_placeholders_are_matched(self, mock_ocr, capsys):
        # Given — one placeholder with a matching ref
        ref = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="![図](IMAGE_PLACEHOLDER_0)"
        )
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages({1: ""}, image_refs=[ref])

        # Then — no warning emitted
        captured = capsys.readouterr()
        assert captured.err == ""

    def test_no_warning_when_markdown_has_no_placeholders(self, mock_ocr, capsys):
        # Given — no placeholder in OCR output, no refs
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="# Plain text, no images"
        )
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages({1: ""}, image_refs=[])

        # Then — no warning
        captured = capsys.readouterr()
        assert captured.err == ""

    def test_unmatched_placeholder_remains_in_output(self, mock_ocr):
        # Given — placeholder with no matching ref
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="![図](IMAGE_PLACEHOLDER_0)"
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: ""}, image_refs=[])

        # Then — unresolved placeholder is left intact in the output
        assert "IMAGE_PLACEHOLDER_0" in result

    def test_partial_match_warns_only_for_unmatched_placeholder(self, mock_ocr, capsys):
        # Given — two placeholders, only the first has a matching ref
        ref = ImageRef(page_number=1, index=0, file_path="images/page01_img01.png")
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1,
            markdown="![A](IMAGE_PLACEHOLDER_0)\n\n![B](IMAGE_PLACEHOLDER_1)",
        )
        converter = Converter(mock_ocr)

        # When
        result = converter.combine_pages({1: ""}, image_refs=[ref])

        # Then — IMAGE_PLACEHOLDER_0 resolved; IMAGE_PLACEHOLDER_1 warned and remains
        captured = capsys.readouterr()
        assert "IMAGE_PLACEHOLDER_0" not in captured.err
        assert "IMAGE_PLACEHOLDER_1" in captured.err
        assert "images/page01_img01.png" in result
        assert "IMAGE_PLACEHOLDER_1" in result

    def test_warning_message_contains_warning_label(self, mock_ocr, capsys):
        # Given — unmatched placeholder
        mock_ocr.process_page.return_value = OCRResult(
            page_number=1, markdown="![図](IMAGE_PLACEHOLDER_2)"
        )
        converter = Converter(mock_ocr)

        # When
        converter.combine_pages({1: ""}, image_refs=[])

        # Then — warning text includes "Warning" (case-insensitive)
        # and the placeholder name
        captured = capsys.readouterr()
        assert "warning" in captured.err.lower()
        assert "IMAGE_PLACEHOLDER_2" in captured.err

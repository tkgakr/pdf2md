"""Tests for main.py — CLI entry point.

Uses click.testing.CliRunner to invoke the CLI without spawning a subprocess.
All heavy dependencies (OCR adapter, PDF processor, image extractor, converter)
are mocked so no real PDF files or API keys are required.

Key contracts verified:
- pdf_paths argument is required (error when omitted)
- --output / -o flag overrides the default output directory
- --dpi flag is forwarded to convert_pdf_to_images
- missing PDF file produces an error message and non-zero exit code
- configuration error (bad OCR_BACKEND) produces an error message and exits
- successful conversion prints file name and output path
- image extraction failure is non-fatal (warning only, processing continues)
- multiple PDF files are all processed in a single invocation
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from pdf2md.main import cli

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_converter_mock(output_file: Path | None = None):
    """Return a Converter mock whose save() returns *output_file* (or a default)."""
    mock = MagicMock()
    mock.combine_pages.return_value = "# Markdown content"
    mock.save.return_value = output_file or Path("/tmp/output/doc/doc.md")
    return mock


def _combined_output(result) -> str:
    """Return stdout + stderr from a CliRunner result."""
    return result.output + (result.stderr if hasattr(result, "stderr") else "")


def _get_call_arg(call_args, key: str, positional_index: int):
    """Return a call argument by keyword name, falling back to positional index."""
    return call_args.kwargs.get(key) or call_args.args[positional_index]


# ---------------------------------------------------------------------------
# Required argument: pdf_paths
# ---------------------------------------------------------------------------


class TestCLIRequiredArguments:
    def test_exits_with_error_when_no_pdf_path_given(self):
        # Given
        runner = CliRunner()

        # When
        result = runner.invoke(cli, [])

        # Then — click should report missing argument
        assert result.exit_code != 0

    def test_shows_usage_when_no_arguments(self):
        # Given
        runner = CliRunner()

        # When
        result = runner.invoke(cli, [])

        # Then
        assert "Usage" in result.output


# ---------------------------------------------------------------------------
# --output / -o option
# ---------------------------------------------------------------------------


class TestCLIOutputOption:
    def test_default_output_is_dot_output(self, tmp_path):
        # Given — a real PDF file path (we mock the actual processing)
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()

        converter_mock = _make_converter_mock(tmp_path / "output" / "doc" / "doc.md")
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            runner.invoke(cli, [str(pdf_path)])

        # Then — output base dir defaults to ./output
        output_dir_used: Path = _get_call_arg(
            converter_mock.save.call_args, "output_dir", 1
        )
        assert "output" in str(output_dir_used)

    def test_custom_output_directory_is_used(self, tmp_path):
        # Given
        pdf_path = tmp_path / "report.pdf"
        pdf_path.touch()
        custom_output = tmp_path / "results"

        converter_mock = _make_converter_mock(custom_output / "report" / "report.md")
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            runner.invoke(cli, ["--output", str(custom_output), str(pdf_path)])

        # Then — save was called with custom output dir as parent base
        output_dir_used: Path = _get_call_arg(
            converter_mock.save.call_args, "output_dir", 1
        )
        assert str(custom_output) in str(output_dir_used)

    def test_short_output_flag_works(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        custom_output = tmp_path / "out"

        converter_mock = _make_converter_mock(custom_output / "doc" / "doc.md")
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            runner.invoke(cli, ["-o", str(custom_output), str(pdf_path)])

        output_dir_used: Path = _get_call_arg(
            converter_mock.save.call_args, "output_dir", 1
        )
        assert str(custom_output) in str(output_dir_used)


# ---------------------------------------------------------------------------
# --dpi option
# ---------------------------------------------------------------------------


class TestCLIDpiOption:
    def test_dpi_is_forwarded_to_convert_pdf_to_images(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ) as mock_convert,
        ):
            runner.invoke(cli, ["--dpi", "150", str(pdf_path)])

        dpi_used = _get_call_arg(mock_convert.call_args, "dpi", 2)
        assert dpi_used == 150

    def test_default_dpi_is_300(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ) as mock_convert,
        ):
            runner.invoke(cli, [str(pdf_path)])

        dpi_used = _get_call_arg(mock_convert.call_args, "dpi", 2)
        assert dpi_used == 300

    def test_rejects_dpi_lower_than_allowed_range(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        runner = CliRunner()

        # When
        result = runner.invoke(cli, ["--dpi", "10", str(pdf_path)])

        # Then
        assert result.exit_code != 0
        assert "invalid value for '--dpi'" in result.output.lower()

    def test_rejects_dpi_higher_than_allowed_range(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        runner = CliRunner()

        # When
        result = runner.invoke(cli, ["--dpi", "1200", str(pdf_path)])

        # Then
        assert result.exit_code != 0
        assert "invalid value for '--dpi'" in result.output.lower()


# ---------------------------------------------------------------------------
# Missing PDF file
# ---------------------------------------------------------------------------


class TestCLIMissingFile:
    def test_exits_nonzero_when_pdf_not_found(self):
        # Given — path that does not exist
        runner = CliRunner()

        with patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()):
            result = runner.invoke(cli, ["/nonexistent/path/document.pdf"])

        # Then
        assert result.exit_code != 0

    def test_prints_error_message_when_pdf_not_found(self):
        # Given
        runner = CliRunner()

        with patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()):
            result = runner.invoke(cli, ["/nonexistent/path/document.pdf"])

        # Then — error message in combined output (stdout or stderr)
        combined = _combined_output(result)
        assert "not found" in combined.lower() or "error" in combined.lower()


# ---------------------------------------------------------------------------
# PDF input limits
# ---------------------------------------------------------------------------


class TestCLIPdfInputLimits:
    def test_exits_when_pdf_exceeds_page_limit(self, tmp_path):
        # Given
        pdf_path = tmp_path / "large.pdf"
        pdf_path.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                side_effect=ValueError("PDF has 700 pages, which exceeds the limit"),
            ),
        ):
            result = runner.invoke(cli, [str(pdf_path)])

        # Then
        assert result.exit_code != 0
        assert "exceeds the limit" in _combined_output(result).lower()


# ---------------------------------------------------------------------------
# Configuration errors
# ---------------------------------------------------------------------------


class TestCLIConfigurationErrors:
    def test_exits_nonzero_on_config_value_error(self):
        # Given — get_ocr_adapter raises ValueError (unknown backend)
        runner = CliRunner()

        with patch(
            "pdf2md.main.get_ocr_adapter", side_effect=ValueError("Unknown OCR_BACKEND")
        ):
            result = runner.invoke(cli, ["document.pdf"])

        assert result.exit_code != 0

    def test_prints_error_message_on_config_error(self):
        # Given
        runner = CliRunner()

        with patch(
            "pdf2md.main.get_ocr_adapter", side_effect=KeyError("ANTHROPIC_API_KEY")
        ):
            result = runner.invoke(cli, ["document.pdf"])

        combined = _combined_output(result)
        assert "configuration" in combined.lower() or "error" in combined.lower()


# ---------------------------------------------------------------------------
# Successful conversion output
# ---------------------------------------------------------------------------


class TestCLISuccessfulConversion:
    def test_prints_processing_message(self, tmp_path):
        # Given
        pdf_path = tmp_path / "report.pdf"
        pdf_path.touch()
        converter_mock = _make_converter_mock(
            tmp_path / "output" / "report" / "report.md"
        )
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            result = runner.invoke(cli, [str(pdf_path)])

        assert "report.pdf" in result.output

    def test_prints_output_file_path(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        expected_output = tmp_path / "output" / "doc" / "doc.md"
        converter_mock = _make_converter_mock(expected_output)
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            result = runner.invoke(cli, [str(pdf_path)])

        assert str(expected_output) in result.output

    def test_exits_zero_on_success(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            result = runner.invoke(cli, [str(pdf_path)])

        assert result.exit_code == 0


# ---------------------------------------------------------------------------
# Image extraction failure is non-fatal
# ---------------------------------------------------------------------------


class TestCLIImageExtractionFailure:
    def test_continues_processing_when_image_extraction_fails(self, tmp_path):
        # Given — extract_images raises but processing must continue
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch(
                "pdf2md.main.extract_images", side_effect=Exception("extraction failed")
            ),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            runner.invoke(cli, [str(pdf_path)])

        # Then — processing completed (combine_pages was still called)
        converter_mock.combine_pages.assert_called_once()

    def test_prints_warning_when_image_extraction_fails(self, tmp_path):
        # Given
        pdf_path = tmp_path / "doc.pdf"
        pdf_path.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", side_effect=Exception("disk error")),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            result = runner.invoke(cli, [str(pdf_path)])

        # Then — warning text appears somewhere in output
        assert "warning" in _combined_output(result).lower()


# ---------------------------------------------------------------------------
# Multiple PDF files
# ---------------------------------------------------------------------------


class TestCLIMultiplePDFs:
    def test_processes_all_pdfs_when_multiple_given(self, tmp_path):
        # Given
        pdf1 = tmp_path / "a.pdf"
        pdf2 = tmp_path / "b.pdf"
        pdf1.touch()
        pdf2.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            runner.invoke(cli, [str(pdf1), str(pdf2)])

        # Then — converter was called twice (once per PDF)
        assert converter_mock.combine_pages.call_count == 2

    def test_prints_each_pdf_filename(self, tmp_path):
        # Given
        pdf1 = tmp_path / "first.pdf"
        pdf2 = tmp_path / "second.pdf"
        pdf1.touch()
        pdf2.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            result = runner.invoke(cli, [str(pdf1), str(pdf2)])

        assert "first.pdf" in result.output
        assert "second.pdf" in result.output

    def test_stops_on_first_missing_file(self, tmp_path):
        # Given — second PDF does not exist
        pdf1 = tmp_path / "exists.pdf"
        pdf1.touch()
        converter_mock = _make_converter_mock()
        runner = CliRunner()

        with (
            patch("pdf2md.main.get_ocr_adapter", return_value=MagicMock()),
            patch("pdf2md.main.Converter", return_value=converter_mock),
            patch("pdf2md.main.extract_images", return_value=[]),
            patch(
                "pdf2md.main.convert_pdf_to_images",
                return_value={1: str(tmp_path / "p1.png")},
            ),
        ):
            result = runner.invoke(cli, [str(pdf1), "/no/such/file.pdf"])

        assert result.exit_code != 0

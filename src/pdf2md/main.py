"""CLI entry point for pdf2md."""

import sys
import tempfile
from pathlib import Path

import click
from dotenv import load_dotenv

from pdf2md.config import get_ocr_adapter
from pdf2md.core.converter import Converter
from pdf2md.core.image_extractor import extract_images
from pdf2md.core.pdf_processor import convert_pdf_to_images

load_dotenv()

_MIN_DPI = 72
_MAX_DPI = 600


@click.command()
@click.argument("pdf_paths", nargs=-1, required=True, metavar="PDF_PATH [PDF_PATH ...]")
@click.option(
    "--output", "-o", default="./output", show_default=True, help="Output directory"
)
@click.option(
    "--dpi",
    default=300,
    type=click.IntRange(_MIN_DPI, _MAX_DPI),
    show_default=True,
    help=f"Page rendering resolution ({_MIN_DPI}-{_MAX_DPI})",
)
def cli(pdf_paths: tuple[str, ...], output: str, dpi: int) -> None:
    """Convert image-scanned PDF files to Markdown using OCR."""

    try:
        ocr = get_ocr_adapter()
    except (ValueError, KeyError) as exc:
        click.echo(f"Configuration error: {exc}", err=True)
        sys.exit(1)

    converter = Converter(ocr)
    output_base = Path(output)

    for pdf_path_str in pdf_paths:
        pdf_path = Path(pdf_path_str)
        if not pdf_path.exists():
            click.echo(f"Error: file not found: {pdf_path}", err=True)
            sys.exit(1)

        file_stem = pdf_path.stem
        output_dir = output_base / file_stem
        output_dir.mkdir(parents=True, exist_ok=True)

        click.echo(f"Processing {pdf_path.name} ...")

        try:
            image_refs = extract_images(str(pdf_path), output_dir=output_dir)
        except Exception as exc:
            click.echo(
                f"Warning: image extraction failed for {pdf_path.name}: {exc}", err=True
            )
            image_refs = []

        with tempfile.TemporaryDirectory() as tmp_dir:
            try:
                page_images = convert_pdf_to_images(
                    str(pdf_path), temp_dir=Path(tmp_dir), dpi=dpi
                )
            except FileNotFoundError:
                click.echo(f"Error: could not open PDF: {pdf_path}", err=True)
                sys.exit(1)
            except ValueError as exc:
                click.echo(f"Error: {exc}", err=True)
                sys.exit(1)

            markdown = converter.combine_pages(page_images, image_refs=image_refs)

        output_file = converter.save(
            markdown, output_dir=output_dir, file_stem=file_stem
        )
        click.echo(f"  -> {output_file}")

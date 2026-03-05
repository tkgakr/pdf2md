"""Core conversion logic — orchestrates page OCR and Markdown assembly."""

import re
import sys
from pathlib import Path

from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRTimeoutError

_PLACEHOLDER_PATTERN = re.compile(r"IMAGE_PLACEHOLDER_\d+")

_PAGE_SEPARATOR = "\n\n---\n\n"


class Converter:
    def __init__(self, ocr: OCRPort) -> None:
        self._ocr = ocr

    def combine_pages(
        self,
        page_image_paths: dict[int, str],
        image_refs: list[ImageRef],
    ) -> str:
        """OCR each page in ascending order and join results with --- separators.

        IMAGE_PLACEHOLDER_N in each page's Markdown is replaced with the
        relative path (images/pageXX_imgYY.png) from the ImageRef.
        Pages that time out are skipped with a warning to stderr.
        """
        page_markdowns: list[str] = []
        for page_number in sorted(page_image_paths.keys()):
            page_refs = [r for r in image_refs if r.page_number == page_number]
            try:
                result = self._ocr.process_page(
                    image_path=page_image_paths[page_number],
                    page_number=page_number,
                    image_refs=page_refs,
                )
            except OCRTimeoutError:
                print(
                    f"Warning: page {page_number} skipped due to OCR timeout",
                    file=sys.stderr,
                )
                continue
            resolved = self._replace_placeholders(
                result.markdown, page_refs, page_number
            )
            page_markdowns.append(resolved)
        return _PAGE_SEPARATOR.join(page_markdowns)

    def save(self, markdown: str, output_dir: Path, file_stem: str) -> Path:
        """Write markdown to output_dir/{file_stem}.md in UTF-8.

        Returns the file path.
        """
        output_file = output_dir / f"{file_stem}.md"
        output_file.write_text(markdown, encoding="utf-8")
        return output_file

    @staticmethod
    def _replace_placeholders(
        markdown: str, page_refs: list[ImageRef], page_number: int
    ) -> str:
        """Replace IMAGE_PLACEHOLDER_N with relative image paths from page_refs.

        Unmatched placeholders are left intact and a warning is printed to stderr.
        """
        result = markdown
        for ref in page_refs:
            result = result.replace(f"IMAGE_PLACEHOLDER_{ref.index}", ref.file_path)

        for placeholder in _PLACEHOLDER_PATTERN.findall(result):
            print(
                f"Warning: {placeholder} on page {page_number} "
                "has no matching image ref",
                file=sys.stderr,
            )
        return result

"""Tesseract OCR adapter for local Japanese text extraction."""

import pytesseract
from PIL import Image

from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRResult


class TesseractOCRAdapter(OCRPort):
    def __init__(self, lang: str = "jpn", config: str = "") -> None:
        self.lang = lang
        self.config = config

    def process_page(
        self,
        image_path: str,
        page_number: int,
        image_refs: list[ImageRef],
    ) -> OCRResult:
        """Extract text from the page image using Tesseract.

        IMAGE_PLACEHOLDER_N markers are appended at the end of the Markdown
        because Tesseract cannot determine inline image positions.
        """
        image = Image.open(image_path)
        text = pytesseract.image_to_string(image, lang=self.lang, config=self.config).strip()

        if image_refs:
            placeholders = "\n\n".join(
                f"![画像](IMAGE_PLACEHOLDER_{ref.index})" for ref in image_refs
            )
            markdown = f"{text}\n\n{placeholders}" if text else placeholders
        else:
            markdown = text

        return OCRResult(page_number=page_number, markdown=markdown)

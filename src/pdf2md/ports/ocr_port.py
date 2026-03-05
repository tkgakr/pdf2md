"""OCR Port — abstract interface and data types for OCR processing."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


class OCRTimeoutError(Exception):
    """Raised by an OCRPort adapter when the OCR request times out."""


@dataclass
class ImageRef:
    page_number: int
    index: int
    file_path: str  # relative path: images/pageXX_imgYY.png


@dataclass
class OCRResult:
    page_number: int
    markdown: str  # may contain IMAGE_PLACEHOLDER_N markers


class OCRPort(ABC):
    @abstractmethod
    def process_page(
        self,
        image_path: str,
        page_number: int,
        image_refs: list[ImageRef],
    ) -> OCRResult:
        """Process one page image and return Markdown text.

        image_refs contains only the embedded images from this page.
        """
        ...

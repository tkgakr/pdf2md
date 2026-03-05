"""PDF to per-page PNG conversion using pypdfium2."""

from pathlib import Path

import pypdfium2

_MAX_PAGES = 500


def convert_pdf_to_images(
    pdf_path: str,
    temp_dir: Path,
    dpi: int,
) -> dict[int, str]:
    """Convert each PDF page to a PNG image at the given DPI.

    Returns a dict mapping 1-based page numbers to image file paths.
    Raises ValueError when page count exceeds safety limit.
    Raises FileNotFoundError or Exception if the PDF cannot be opened.
    """
    # scale = dpi / 72 is the pypdfium2 convention
    scale = dpi / 72
    pdf = pypdfium2.PdfDocument(pdf_path)
    page_count = len(pdf)
    if page_count > _MAX_PAGES:
        raise ValueError(
            f"PDF has {page_count} pages, which exceeds the limit of {_MAX_PAGES}"
        )

    result: dict[int, str] = {}
    for zero_based_idx in range(page_count):
        page_number = zero_based_idx + 1
        page = pdf[zero_based_idx]
        bitmap = page.render(scale=scale)
        pil_image = bitmap.to_pil()
        image_path = temp_dir / f"page{page_number:02d}.png"
        pil_image.save(str(image_path))
        result[page_number] = str(image_path)
    return result

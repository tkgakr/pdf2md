"""Embedded image extraction from PDF pages."""

from pathlib import Path

import pypdfium2

from pdf2md.ports.ocr_port import ImageRef

# pypdfium2 page object type constants
# FPDF_PAGEOBJ_TEXT = 1, FPDF_PAGEOBJ_PATH = 2, FPDF_PAGEOBJ_IMAGE = 3
_FPDF_PAGEOBJ_IMAGE = 3

# Resolution scale for fallback page rendering (72 dpi * scale = output DPI)
_FALLBACK_RENDER_SCALE = 4  # 帳票文字を判読可能にするため 288 DPI 以上を確保する

_IMAGES_SUBDIR = "images"


def _make_image_filename(page_number: int, img_number: int) -> str:
    """Return the canonical filename for an extracted image.

    Both embedded extraction and fallback rendering must use this function
    so that the naming convention has a single source of truth.
    """
    return f"page{page_number:02d}_img{img_number:02d}.png"


def _extract_embedded_images(
    page,
    page_number: int,
    images_dir: Path,
) -> list[ImageRef]:
    """Extract embedded image objects from a single PDF page.

    Returns an empty list if the page contains no image objects.
    """
    refs: list[ImageRef] = []
    img_index = 0
    for obj in page.get_objects():
        if obj.type != _FPDF_PAGEOBJ_IMAGE:
            continue
        # img_index is 0-based; filename uses 1-based numbering
        filename = _make_image_filename(page_number, img_index + 1)
        save_path = images_dir / filename
        bitmap = obj.get_bitmap()
        bitmap.to_pil().save(str(save_path))
        file_path = f"{_IMAGES_SUBDIR}/{filename}"
        refs.append(
            ImageRef(page_number=page_number, index=img_index, file_path=file_path)
        )
        img_index += 1
    return refs


def _render_page_as_fallback(
    page,
    page_number: int,
    images_dir: Path,
) -> ImageRef:
    """Render the entire page as a PNG when no embedded images are found.

    Used for scanned PDFs where the page content is a raster image but is not
    stored as an embedded image object (e.g. entire page rendered as drawing
    commands). Renders at high DPI via the scale parameter.
    """
    filename = _make_image_filename(page_number, 1)
    save_path = images_dir / filename
    bitmap = page.render(scale=_FALLBACK_RENDER_SCALE)
    bitmap.to_pil().save(str(save_path))
    file_path = f"{_IMAGES_SUBDIR}/{filename}"
    return ImageRef(page_number=page_number, index=0, file_path=file_path)


def extract_images(
    pdf_path: str,
    output_dir: Path,
) -> list[ImageRef]:
    """Extract all embedded images from the PDF.

    For pages with embedded image objects, saves each image to
    output_dir/images/pageXX_imgYY.png and creates a corresponding ImageRef.

    For pages with no embedded image objects (e.g. scanned documents where
    the entire page is a raster image), renders the full page at high
    resolution as a fallback and creates one ImageRef with index=0.

    Returns a list of ImageRef objects. file_path in each ImageRef is the
    relative path (images/pageXX_imgYY.png) for use in Markdown output.
    """
    images_dir = output_dir / _IMAGES_SUBDIR
    images_dir.mkdir(parents=True, exist_ok=True)

    refs: list[ImageRef] = []

    with pypdfium2.PdfDocument(pdf_path) as pdf:
        for zero_based_idx in range(len(pdf)):
            page_number = zero_based_idx + 1
            page = pdf[zero_based_idx]
            embedded = _extract_embedded_images(page, page_number, images_dir)
            if embedded:
                refs.extend(embedded)
            else:
                refs.append(_render_page_as_fallback(page, page_number, images_dir))

    return refs

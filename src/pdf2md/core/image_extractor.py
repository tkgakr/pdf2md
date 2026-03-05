"""Embedded image extraction from PDF pages."""

from pathlib import Path

import pypdfium2

from pdf2md.ports.ocr_port import ImageRef

# pypdfium2 page object type constant for image objects
_FPDF_PAGEOBJ_IMAGE = 1


def extract_images(
    pdf_path: str,
    output_dir: Path,
) -> list[ImageRef]:
    """Extract all embedded images from the PDF.

    Saves each image to output_dir/images/pageXX_imgYY.png and returns
    a list of ImageRef objects. file_path in each ImageRef is the relative
    path (images/pageXX_imgYY.png) for use in Markdown output.
    """
    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    pdf = pypdfium2.PdfDocument(pdf_path)
    refs: list[ImageRef] = []

    for zero_based_idx in range(len(pdf)):
        page_number = zero_based_idx + 1
        page = pdf[zero_based_idx]
        img_index = 0
        for obj in page.get_objects():
            if obj.type != _FPDF_PAGEOBJ_IMAGE:
                continue
            # img_index is 0-based; filename uses 1-based numbering
            filename = f"page{page_number:02d}_img{img_index + 1:02d}.png"
            save_path = images_dir / filename
            bitmap = obj.get_bitmap()
            bitmap.to_pil().save(str(save_path))
            file_path = f"images/{filename}"
            refs.append(
                ImageRef(page_number=page_number, index=img_index, file_path=file_path)
            )
            img_index += 1

    return refs

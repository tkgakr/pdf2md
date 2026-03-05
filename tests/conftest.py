"""Shared pytest fixtures for pdf2md tests."""

from unittest.mock import MagicMock

import pytest

from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRResult


@pytest.fixture
def make_image_ref():
    """Factory fixture for ImageRef instances."""

    def _make(page_number: int, index: int) -> ImageRef:
        filename = f"page{page_number:02d}_img{index + 1:02d}.png"
        return ImageRef(
            page_number=page_number,
            index=index,
            file_path=f"images/{filename}",
        )

    return _make


@pytest.fixture
def mock_ocr_port():
    """Mock OCRPort that returns empty markdown by default."""
    mock = MagicMock(spec=OCRPort)
    mock.process_page.return_value = OCRResult(page_number=1, markdown="")
    return mock


@pytest.fixture
def minimal_png_bytes() -> bytes:
    """Minimal valid 1x1 white PNG as bytes."""
    return (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00"
        b"\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
        b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )


@pytest.fixture
def sample_image_path(tmp_path, minimal_png_bytes) -> str:
    """A real PNG file path for adapter testing."""
    image_path = tmp_path / "page01.png"
    image_path.write_bytes(minimal_png_bytes)
    return str(image_path)

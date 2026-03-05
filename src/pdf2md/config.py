"""Configuration — reads environment variables and returns the correct OCR adapter."""

import os

from pdf2md.ports.ocr_port import OCRPort


def get_ocr_adapter() -> OCRPort:
    """Instantiate and return the OCR adapter selected by OCR_BACKEND.

    Raises ValueError when OCR_BACKEND is missing or unrecognised.
    Raises KeyError when a required variable (e.g. ANTHROPIC_API_KEY) is absent.
    """
    backend = os.environ["OCR_BACKEND"]

    if backend == "claude":
        api_key = os.environ["ANTHROPIC_API_KEY"]
        model = os.environ.get("CLAUDE_MODEL", "claude-opus-4-6")
        import anthropic

        from pdf2md.adapters.claude_ocr_adapter import ClaudeOCRAdapter

        client = anthropic.Anthropic(api_key=api_key)
        return ClaudeOCRAdapter(client=client, model=model)

    if backend == "tesseract":
        lang = os.environ.get("TESSERACT_LANG", "jpn")
        config = os.environ.get("TESSERACT_CONFIG", "")
        from pdf2md.adapters.tesseract_ocr_adapter import TesseractOCRAdapter

        return TesseractOCRAdapter(lang=lang, config=config)

    raise ValueError(f"Unknown OCR_BACKEND value: {backend!r}")

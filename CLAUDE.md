# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

CLI tool that converts image-scanned PDF files into Markdown text using OCR. Targets Japanese documents containing tables and embedded images.

See `PLAN.md` for the implementation roadmap and `SPEC.md` for detailed specifications.

## Development Commands

```bash
# Install dependencies
uv sync

# Run the CLI
uv run img2txt-pdf [OPTIONS] PDF_PATH [PDF_PATH ...]

# Run tests (unit + integration, no API cost)
uv run pytest

# Run a single test file
uv run pytest tests/path/to/test_file.py

# Run a single test
uv run pytest tests/path/to/test_file.py::test_function_name

# Run only tests that hit the real Claude API (manual, incurs cost)
uv run pytest -m claude_api
```

## Development Approach

**All implementation must follow Kent Beck-style TDD:**
1. Write a failing test (Red)
2. Write the minimum code to pass (Green)
3. Refactor (Refactor)

Never write implementation code without a failing test first.

## Testing Strategy

Tests must not incur API costs. Follow this layering:

| レイヤー | 対象 | 手法 | コスト |
|---|---|---|---|
| Unit | `converter.py`, `pdf_processor.py`, `image_extractor.py` | `OCRPort` をモック (`unittest.mock`) | 無料 |
| Unit | `ClaudeOCRAdapter` | `anthropic.Anthropic` クライアントをモック | 無料 |
| Integration | `TesseractOCRAdapter` | Tesseract をローカル実行 | 無料 |
| E2E (手動) | `ClaudeOCRAdapter` | 実際のClaude APIを呼び出す | 有料 |

- `uv run pytest` はデフォルトで unit + integration のみ実行（無料）
- 実Claude APIを使うテストは `@pytest.mark.claude_api` でマークし、CI・通常実行から除外する

## Architecture

Port and Adapter pattern. The OCR backend is selected via `OCR_BACKEND` in `.env` and injected into the core logic — the core never imports adapters directly.

```
src/img2txt_pdf/
├── ports/ocr_port.py          # OCRPort (ABC) + OCRResult + ImageRef dataclasses
├── adapters/
│   ├── claude_ocr_adapter.py  # ClaudeOCRAdapter implements OCRPort
│   └── tesseract_ocr_adapter.py  # TesseractOCRAdapter implements OCRPort
├── core/
│   ├── converter.py           # Receives OCRPort, orchestrates page processing
│   ├── pdf_processor.py       # PDF → per-page PNG images (300 DPI via pypdfium2)
│   └── image_extractor.py     # Extracts embedded images from PDF
├── config.py                  # Reads .env, instantiates and returns the correct adapter
└── main.py                    # click CLI; calls config.py then converter.py
```

**Key rule:** `converter.py` depends only on `OCRPort` (the port), never on a concrete adapter. Adding a new backend = add one adapter file + one `OCR_BACKEND` value.

## Environment Configuration

Copy `.env.example` to `.env` and fill in values:

```dotenv
OCR_BACKEND=claude          # "claude" or "tesseract"
ANTHROPIC_API_KEY=          # Required when OCR_BACKEND=claude
CLAUDE_MODEL=claude-opus-4-6
```

Tesseract backend also requires system dependencies:
```bash
brew install tesseract tesseract-lang
```

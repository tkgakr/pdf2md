"""Claude Vision API adapter for OCR processing."""

import base64
import time

from anthropic import APITimeoutError, RateLimitError

from pdf2md.ports.ocr_port import ImageRef, OCRPort, OCRResult, OCRTimeoutError

_MAX_RETRIES = 3
_MAX_TOKENS = 4096

_SYSTEM_PROMPT = (
    "あなたは日本語文書のOCRと構造化を行うアシスタントです。\n"
    "画像から文字・表・構造を正確に読み取り、Markdownに変換してください。"
)

_USER_PROMPT = (
    "以下の画像はPDFの1ページです。内容を以下のルールでMarkdownに変換してください。\n\n"
    "- 見出し・段落の構造を保持する\n"
    "- 表はGFMのテーブル記法で再現する\n"
    "- 画像・図表は `![説明文](IMAGE_PLACEHOLDER_N)` で示す（Nは0始まりの連番）\n"
    "- ページ番号・ヘッダー・フッターは除外する\n"
    "- 読み取れない文字は `[判読不能]` と記載する"
)


class ClaudeOCRAdapter(OCRPort):
    def __init__(self, client: object, model: str) -> None:
        self._client = client
        self.model = model

    def process_page(
        self,
        image_path: str,
        page_number: int,
        image_refs: list[ImageRef],
    ) -> OCRResult:
        """Send the page image to Claude and return Markdown text.

        Retries up to _MAX_RETRIES times on RateLimitError with exponential
        backoff (1 s, 2 s, 4 s). APITimeoutError is re-raised as OCRTimeoutError.
        All other errors propagate immediately.
        """
        image_data = self._encode_image(image_path)
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = self._client.messages.create(
                    model=self.model,
                    max_tokens=_MAX_TOKENS,
                    system=_SYSTEM_PROMPT,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": "image/png",
                                        "data": image_data,
                                    },
                                },
                                {"type": "text", "text": _USER_PROMPT},
                            ],
                        }
                    ],
                )
                return OCRResult(
                    page_number=page_number,
                    markdown=response.content[0].text,
                )
            except APITimeoutError as exc:
                raise OCRTimeoutError(
                    f"OCR request timed out for page {page_number}"
                ) from exc
            except RateLimitError:
                if attempt == _MAX_RETRIES:
                    raise
                # Exponential backoff: 1 s, 2 s, 4 s
                time.sleep(2**attempt)
        # Every iteration either returns, raises OCRTimeoutError,
        # or raises RateLimitError. This line is unreachable but
        # required to satisfy the -> OCRResult return type.
        raise AssertionError(
            "unreachable: retry loop exhausted without returning or raising"
        )

    @staticmethod
    def _encode_image(image_path: str) -> str:
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

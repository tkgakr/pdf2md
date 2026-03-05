# pdf2md 仕様書

## 1. コマンドラインインターフェース

### 基本構文

```bash
uv run pdf2md [OPTIONS] PDF_PATH [PDF_PATH ...]
```

### 引数・オプション

| 引数/オプション | 型 | 必須 | デフォルト | 説明 |
|---|---|---|---|---|
| `PDF_PATH` | パス | ✅ | - | 変換対象のPDFファイル（複数指定可） |
| `--output`, `-o` | パス | - | `./output` | 出力先ディレクトリ |
| `--dpi` | 整数 | - | `300` | ページ画像化の解像度 |

> バックエンドの切り替えは `.env` の `OCR_BACKEND` で行う（CLIオプションではなく環境設定）

### 使用例

```bash
# 単一ファイル（.envのOCR_BACKENDを使用）
uv run pdf2md document.pdf

# 複数ファイル・出力先指定
uv run pdf2md -o ./results doc1.pdf doc2.pdf doc3.pdf

# 解像度指定
uv run pdf2md --dpi 400 document.pdf
```

## 2. アーキテクチャ: ポートアンドアダプターパターン

### OCR Port（抽象インターフェース）

```python
# src/pdf2md/ports/ocr_port.py

from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class ImageRef:
    page_number: int
    index: int
    file_path: str  # relative path: images/pageXX_imgYY.png

@dataclass
class OCRResult:
    page_number: int
    markdown: str   # IMAGE_PLACEHOLDERを含むMarkdown

class OCRTimeoutError(Exception):
    """OCR処理のタイムアウトを示す例外。
    各アダプターはバックエンド固有のタイムアウト例外をこの例外に変換して送出する。"""
    pass

class OCRPort(ABC):
    @abstractmethod
    def process_page(
        self,
        image_path: str,
        page_number: int,
        image_refs: list[ImageRef],
    ) -> OCRResult:
        """
        ページ画像をOCR処理しMarkdownを返す。
        image_refs: そのページから抽出された埋め込み画像のリスト
        """
        ...
```

### アダプター一覧

| アダプター | クラス名 | `OCR_BACKEND` 値 | 外部依存 |
|---|---|---|---|
| Claude Vision API | `ClaudeOCRAdapter` | `claude` | Anthropic APIキー |
| Tesseract | `TesseractOCRAdapter` | `tesseract` | Tesseract + 日本語パック |

### アダプター選択フロー

```
.env の OCR_BACKEND を読み込む
  │
  ├─ "claude"     → ClaudeOCRAdapter を生成
  └─ "tesseract"  → TesseractOCRAdapter を生成
         │
         ↓
  converter.py に OCRPort として注入
```

## 3. 環境設定

### `.env` ファイル

```dotenv
# OCRバックエンド選択: "claude" or "tesseract"
OCR_BACKEND=claude

# Claude使用時のみ必要
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxx
CLAUDE_MODEL=claude-opus-4-6

# Tesseract使用時のオプション
TESSERACT_LANG=jpn
TESSERACT_CONFIG=
```

### `.env.example`（Git管理用テンプレート）

```dotenv
OCR_BACKEND=claude
ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-opus-4-6
TESSERACT_LANG=jpn
TESSERACT_CONFIG=
```

### 依存パッケージ（`pyproject.toml`）

```toml
[project]
dependencies = [
    "anthropic>=0.49.0",
    "pypdfium2>=4.0.0",
    "pytesseract>=0.3.10",
    "Pillow>=10.0.0",
    "click>=8.0.0",
    "python-dotenv>=1.0.0",
]

[dependency-groups]
dev = [
    "pytest>=8.0.0",
    "pytest-mock>=3.0.0",
]
```

### Tesseract使用時の追加セットアップ（macOS）

```bash
brew install tesseract tesseract-lang
```

## 4. 処理フロー

```
入力: PDFファイル
  │
  ├─[1] PDF内埋め込み画像の抽出
  │       └─ output/{ファイル名}/images/ に保存
  │       └─ ImageRef リストを生成
  │
  ├─[2] PDFを1ページずつ画像に変換（300 DPI）
  │       └─ 一時ディレクトリに保存（処理後に削除）
  │
  ├─[3] ページごとに OCRPort.process_page() を呼び出し
  │       └─ image_refs は該当ページのもののみ（converter が page_number でフィルタして渡す）
  │       └─ ClaudeOCRAdapter または TesseractOCRAdapter が処理
  │       └─ OCRResult（Markdown文字列）を返す
  │       └─ IMAGE_PLACEHOLDER_N を image_refs[N].file_path で置換（ページ処理ごとに実行）
  │       └─ image_refs の数と一致しないプレースホルダーは警告を出力し、そのまま残す
  │       └─ OCRTimeoutError 発生時は該当ページをスキップし、警告を stderr に出力
  │
  ├─[4] 全ページのMarkdownを `---`（水平線）で結合（converter.py が挿入）
  │
  └─[5] Markdownファイルを出力
          └─ output/{ファイル名}/{ファイル名}.md
```

## 5. 各アダプターの仕様

### Claude アダプター (`ClaudeOCRAdapter`)

**システムプロンプト:**
```
あなたは日本語文書のOCRと構造化を行うアシスタントです。
画像から文字・表・構造を正確に読み取り、Markdownに変換してください。
```

**ユーザープロンプト:**
```
以下の画像はPDFの1ページです。内容を以下のルールでMarkdownに変換してください。

- 見出し・段落の構造を保持する
- 表はGFMのテーブル記法で再現する
- 画像・図表は `![説明文](IMAGE_PLACEHOLDER_N)` で示す（Nは0始まりの連番）
- ページ番号・ヘッダー・フッターは除外する
- 読み取れない文字は `[判読不能]` と記載する
```

**リクエスト構造:**
```python
{
    "model": "<CLAUDE_MODEL>",
    "max_tokens": 8192,
    "system": "<システムプロンプト>",
    "messages": [{
        "role": "user",
        "content": [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": "<base64エンコード済み画像>"
                }
            },
            {"type": "text", "text": "<ユーザープロンプト>"}
        ]
    }]
}
```

### Tesseract アダプター (`TesseractOCRAdapter`)

- `pytesseract.image_to_string(image, lang='jpn')` でテキスト抽出
- 表の検出はベストエフォート（構造が単純な表のみ対応）
- `IMAGE_PLACEHOLDER_N`（Nは0始まりの連番）をMarkdown末尾に配置する（画像の位置推定が困難なため）
- converter.py が統一的にプレースホルダーを実際の画像パスに置換する（Claude/Tesseract 共通）
- **注意:** Claude比で精度は劣る。複雑な表・縦書き・手書きは誤認識が多い

## 6. 出力仕様

### ディレクトリ構成

```
output/
└── {入力ファイル名（拡張子なし）}/
    ├── {入力ファイル名}.md
    └── images/
        ├── page01_img01.png
        ├── page01_img02.png
        ├── page03_img01.png
        └── ...
```

### 画像ファイル命名規則

```
page{ページ番号2桁}_img{連番2桁}.png

例:
  page01_img01.png  → 1ページ目の1枚目の画像
  page03_img02.png  → 3ページ目の2枚目の画像
```

### Markdown仕様

- 文字コード: UTF-8
- 改行コード: LF
- 見出し: `#`〜`###` を文書構造に合わせて使用
- 表: GFM（GitHub Flavored Markdown）テーブル記法
- 画像参照: 相対パス（`images/pageXX_imgYY.png`）
- ページ区切り: `---`（水平線）でページ境界を明示（`converter.py` がページ結合時に挿入）

### Markdownサンプル

```markdown
# 業務手順書

## 第1章 概要

本書類は...

---

## 第2章 手順

### 2.1 事前準備

| 手順 | 担当 | 期限 |
|---|---|---|
| 申請書類の準備 | 担当者A | 3営業日前 |
| 承認依頼 | 上長 | 2営業日前 |

### 2.2 フロー図

![フロー図](images/page05_img01.png)

---
```

## 7. エラーハンドリング

| エラー種別 | 対処 |
|---|---|
| PDFファイルが見つからない | エラーメッセージを表示して終了 |
| `OCR_BACKEND` が未設定・不正値 | 設定方法を案内して終了 |
| `ANTHROPIC_API_KEY` が未設定（claudeバックエンド時） | `.env` の設定方法を案内して終了 |
| Tesseractがインストールされていない | インストール手順を案内して終了 |
| API レート制限 (429) | 指数バックオフで最大3回リトライ（初期1秒・乗数2: 1s → 2s → 4s） |
| API タイムアウト（60秒） | エラーメッセージを表示・該当ページをスキップ |
| 画像抽出失敗 | 警告を表示してOCR処理は続行 |
| プレースホルダー不一致（`IMAGE_PLACEHOLDER_N` の N が `image_refs` の範囲外） | 警告を stderr に出力し、プレースホルダーをそのまま残す |

## 8. 非機能要件

- 1ページあたりの処理時間: 30秒以内を目安
- 一時ファイルは処理完了後に自動削除
- 処理中断時（Ctrl+C）でも一時ファイルは削除する
- 既存の出力ファイルは上書き確認なしで上書きする（初期実装）

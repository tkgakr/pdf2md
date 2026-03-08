# pdf2md

イメージスキャンされたPDFファイルをMarkdownテキストに変換するCLIツール。
日本語書類（表・画像含む）を対象とし、OCRバックエンドを環境設定で切り替えられます。

## 特徴

- 日本語文書のOCR変換（見出し・表・画像の構造を保持）
- PDF内の埋め込み画像を自動抽出・保存
- OCRバックエンドの切り替え（Claude Vision API / Tesseract）
- 複数PDFの一括変換

## セットアップ

### 前提条件

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)

### インストール

```bash
git clone <repository-url>
cd pdf2md
uv sync
```

### 環境設定

`.env` ファイルをプロジェクトルートに作成してください。

**Claude バックエンド（推奨・高精度）:**

```dotenv
OCR_BACKEND=claude
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxx
CLAUDE_MODEL=claude-opus-4-6
```

**Tesseract バックエンド（ローカル・無料）:**

```dotenv
OCR_BACKEND=tesseract
TESSERACT_LANG=jpn
TESSERACT_CONFIG=
```

| 変数 | デフォルト | 説明 |
|---|---|---|
| `TESSERACT_LANG` | `jpn` | Tesseractの言語指定（例: `jpn+eng`） |
| `TESSERACT_CONFIG` | （空） | Tesseractの追加設定（例: `--psm 6`） |

Tesseract使用時はシステムへのインストールも必要です:

```bash
# macOS
brew install tesseract tesseract-lang
```

## 使い方

```bash
# 単一ファイルの変換
uv run pdf2md document.pdf

# 複数ファイルの変換
uv run pdf2md doc1.pdf doc2.pdf doc3.pdf

# 出力先を指定
uv run pdf2md -o ./results document.pdf

# 解像度を指定（72-600 DPI、デフォルト: 300）
uv run pdf2md --dpi 400 document.pdf
```

### 出力

```
output/
└── {入力ファイル名}/
    ├── {入力ファイル名}.md   # 変換済みMarkdown
    └── images/
        ├── page01_img01.png
        ├── page03_img01.png
        └── ...
```

## アーキテクチャ

ポートアンドアダプターパターンを採用し、OCRバックエンドの差し替えを容易にしています。

```
src/pdf2md/
├── ports/ocr_port.py              # OCRPort（抽象インターフェース）
├── adapters/
│   ├── claude_ocr_adapter.py      # Claude Vision API アダプター
│   └── tesseract_ocr_adapter.py   # Tesseract アダプター
├── core/
│   ├── converter.py               # 変換ロジック（OCRPort に依存）
│   ├── pdf_processor.py           # PDF → ページ画像変換
│   └── image_extractor.py         # PDF内埋め込み画像の抽出
├── config.py                      # 環境変数からアダプターを選択・生成
└── main.py                        # CLI エントリーポイント
```

## 開発

```bash
# テスト実行（unit + integration、APIコストなし）
uv run pytest

# 単一テストファイルの実行
uv run pytest tests/path/to/test_file.py

# 実際のClaude APIを使うテスト（手動・有料）
uv run pytest -m claude_api
```

## Tesseract で日本語を高精度に解析するためのTips

Tesseract バックエンドはローカルで無料実行できますが、日本語の認識精度を上げるにはいくつかの工夫が有効です。

### 1. 言語データの選択

`tesseract-lang` に含まれる標準の `jpn` トレーニングデータでも動作しますが、より高精度な **LSTM ベスト版**を使うと認識率が向上します。

```bash
# best モデルをダウンロードして配置（macOS + Homebrew の場合）
TESSDATA_DIR=$(brew --prefix)/share/tessdata
curl -L -o "$TESSDATA_DIR/jpn.traineddata" \
  https://github.com/tesseract-ocr/tessdata_best/raw/main/jpn.traineddata
curl -L -o "$TESSDATA_DIR/jpn_vert.traineddata" \
  https://github.com/tesseract-ocr/tessdata_best/raw/main/jpn_vert.traineddata
```

- `jpn_vert` は縦書き文書向けのモデルです。縦書きPDFを扱う場合に追加してください。

> **注意:** `tessdata_best` は高精度ですが処理速度が遅く、スキャン品質が低い画像ではかえって認識精度が悪化する場合があります。悪化した場合は `brew reinstall tesseract-lang` で標準モデルに戻してください。

### 2. 入力画像の品質を上げる

Tesseract は入力画像の品質に大きく依存します。

| 項目 | 推奨値 | 備考 |
|---|---|---|
| 解像度 (DPI) | **300 以上** | `--dpi 400` など高めに設定すると精度向上 |
| 色 | グレースケールまたは白黒二値化 | カラーノイズを排除できる |
| 傾き | 0° に補正済み | スキャン時の傾きは認識率を大幅に下げる |

```bash
# DPI を上げて変換する例
uv run pdf2md --dpi 400 document.pdf
```

### 3. 画像の前処理（上級者向け）

スキャン品質が低い場合は、Pillow や OpenCV で前処理を行うと改善します。

- **二値化 (Binarization):** 背景と文字のコントラストを明確にする（大津の二値化が有効）
- **ノイズ除去:** メディアンフィルタやガウシアンブラーで細かいノイズを消す
- **傾き補正 (Deskew):** スキャン時の微小な傾きを自動補正する

### 4. PSM（Page Segmentation Mode）の理解

Tesseract の `--psm` オプションでページ構造の解析方法を指定できます。文書の種類に応じて適切なモードを選ぶと精度が上がります。

| PSM | 説明 | 用途 |
|---|---|---|
| 3 | 完全自動ページセグメンテーション（デフォルト） | 一般的な文書 |
| 4 | 可変サイズの単一カラムテキスト | 段組みなしの文書 |
| 6 | 均一なブロックテキスト | 表やリスト |
| 11 | テキストを可能な限り多く検出 | レイアウトが複雑な文書 |

> **注:** 現在の pdf2md の Tesseract アダプターはデフォルト設定（PSM 3）で動作します。PSM の変更が必要な場合は `pytesseract.image_to_string()` の `config` 引数で指定できます。

### 5. 日本語 + 英語の混在文書

日本語と英語が混在する場合は、言語を複数指定すると両方の認識精度が上がります。

```python
# 例: pytesseract での指定
pytesseract.image_to_string(image, lang="jpn+eng")
```

詳細は [PLAN.md](PLAN.md)（実装計画）と [SPEC.md](SPEC.md)（仕様書）を参照してください。

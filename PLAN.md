# pdf2md 実装計画

## 概要

イメージスキャンされたPDFファイルを、Markdownテキストに変換するCLIツール。
ポートアンドアダプターパターンを採用し、OCRバックエンドを環境設定で切り替え可能にする。

## 要件

- 対象: 日本語書類（表・画像含む）、20ページ程度 × 5ファイル
- 出力: Markdown（表・見出し構造を保持）
- 画像: PDF内の埋め込み画像を別途抽出して保存
- 精度優先（コストよりも正確な変換を優先）
- OCRバックエンドを環境設定で切り替え可能（Claude / Tesseract）

## アーキテクチャ: ポートアンドアダプターパターン

```
┌─────────────────────────────────────────────────┐
│                   Application Core               │
│                                                  │
│  main.py ──► converter.py ──► [OCR Port]        │
│                    │                             │
│             pdf_processor.py                     │
│             image_extractor.py                   │
└─────────────────────────┬───────────────────────┘
                           │ implements
          ┌────────────────┴────────────────┐
          │                                 │
   [Claude Adapter]                [Tesseract Adapter]
   claude_ocr_adapter.py          tesseract_ocr_adapter.py
   (Claude Vision API)            (ローカルOCR)
```

- **Port** (`ocr_port.py`): OCR処理の抽象インターフェース
- **Adapter**: Portを実装した具体的なOCRバックエンド
- バックエンドの選択は `.env` の `OCR_BACKEND` で制御

## 技術スタック

| 役割 | 採用技術 | 備考 |
|---|---|---|
| パッケージ管理 | uv | ユーザー指定 |
| Python バージョン | 3.13.2 | ユーザー環境 |
| PDF→ページ画像変換 | pypdfium2 | poppler不要・軽量 |
| PDF内画像抽出 | pypdfium2 | 同上 |
| OCR（Claudeアダプター） | anthropic (claude-opus-4-6) | 精度最優先 |
| OCR（Tesseractアダプター） | pytesseract + Pillow | ローカル・無料 |
| CLIインターフェース | click | シンプルなCLI構築 |
| 環境変数管理 | python-dotenv | バックエンド選択・APIキー管理 |

## ディレクトリ構成

```
pdf2md/
├── pyproject.toml
├── .env                        # 環境設定（Gitには含めない）
├── .env.example                # 設定テンプレート（Git管理）
├── .gitignore
├── PLAN.md                     # 本ファイル
├── SPEC.md                     # 仕様書
├── src/
│   └── pdf2md/
│       ├── __init__.py
│       ├── main.py             # CLIエントリーポイント
│       ├── config.py           # 設定読み込み・アダプター選択
│       ├── ports/
│       │   └── ocr_port.py     # OCR抽象インターフェース（Port）
│       ├── adapters/
│       │   ├── claude_ocr_adapter.py      # Claude Vision APIアダプター
│       │   └── tesseract_ocr_adapter.py   # Tesseractアダプター
│       └── core/
│           ├── converter.py        # メイン変換ロジック
│           ├── pdf_processor.py    # PDF→ページ画像変換
│           └── image_extractor.py  # PDF内埋め込み画像抽出
└── output/                     # デフォルト出力先（Gitには含めない）
```

## 実装ステップ

### Step 1: プロジェクト初期化
- [x] `uv init` でプロジェクト作成
- [x] `pyproject.toml` に依存関係を追加（`[project.dependencies]` に本番依存、`[dependency-groups] dev` に `pytest`・`pytest-mock` を追加）
- [x] `.gitignore` を設定（`.env`, `output/`, `__pycache__/` 等）
- [ ] `.env.example` を作成
- [x] `uv sync` で開発依存を含めて環境セットアップ確認（`uv run pytest` が実行できること）

### Step 2: OCR Port定義 (`ports/ocr_port.py`)
- [x] **[Red]** `OCRPort` の型チェックやインスタンス検証をするテストを先に作成
- [x] `ImageRef` データクラスを定義（page_number, index, file_path）
- [x] `OCRResult` データクラスを定義（markdown, page_number）
- [x] `OCRTimeoutError` 例外クラスを定義（Port/Adapter 境界を越えるタイムアウト通知用）
- [x] `OCRPort` 抽象基底クラスを定義
- [x] `process_page(image_path, page_number, image_refs)` を抽象メソッドとして定義

### Step 3: PDF処理モジュール (`core/pdf_processor.py`)
- [x] **[Red]** 変換結果の型・ページ数・DPIを検証するテストを先に作成
- [x] PDFを1ページずつ300 DPIの画像（PNG）に変換
- [x] 変換した画像を一時ディレクトリに保存
- [x] 一時ディレクトリは `try/finally` または `contextlib.ExitStack` で管理し、Ctrl+C 中断時も削除されることを保証する

### Step 4: 画像抽出モジュール (`core/image_extractor.py`)
- [x] **[Red]** ImageRef のフィールド・命名規則・ファイル保存を検証するテストを先に作成
- [x] PDF内に埋め込まれた画像を抽出
- [x] `output/{入力ファイル名}/images/` に連番で保存（例: `page03_img01.png`）
- [x] `ImageRef.file_path` は `images/pageXX_imgYY.png` 形式の相対パスとして返す（Markdown 参照用）

### Step 5: Claudeアダプター (`adapters/claude_ocr_adapter.py`)
- [x] **[Red]** リクエスト構造・リトライ動作・タイムアウトラップを検証するテストを先に作成
- [x] `OCRPort` を実装
- [x] ページ画像をBase64エンコードしてClaude Vision APIへ送信
- [x] システムプロンプトは `system` トップレベルフィールドとして渡す（`role:"system"` は不可）
- [x] 日本語・表・見出しを正確にMarkdownへ変換するプロンプト設計
- [x] レート制限: 指数バックオフ（1s → 2s → 4s）で最大3回リトライ
- [x] タイムアウト: 60秒で `APITimeoutError` を `OCRTimeoutError` に変換して再スローする（Port/Adapter 境界を保護）

### Step 6: Tesseractアダプター (`adapters/tesseract_ocr_adapter.py`)
- [x] **[Red]** OCR結果の形式・言語設定を検証するテストを先に作成
- [x] `OCRPort` を実装
- [x] `pytesseract` で日本語OCR（`lang='jpn'`）
- [x] テキスト抽出結果をMarkdown形式に整形
- [x] `IMAGE_PLACEHOLDER_N`（Nは0始まりの連番）をMarkdown末尾に配置（置換は converter.py が統一的に実行）
- [ ] 表の再構築（ベストエフォート）

### Step 7: 設定モジュール (`config.py`)
- [x] **[Red]** バックエンド選択ロジックを検証するテストを先に作成
- [x] `.env` から `OCR_BACKEND` を読み込む
- [x] バックエンドに応じたアダプターインスタンスを生成して返す

### Step 8: 変換コア (`core/converter.py`)
- [x] **[Red]** ページ順序・セパレータ・プレースホルダー置換・タイムアウトスキップを検証するテストを先に作成
- [x] OCR Portを受け取り、ページ処理・Markdown結合を実行
- [x] ページごとに `IMAGE_PLACEHOLDER_N` を該当ページの `image_refs[N].file_path` で置換する（ページ処理直後に実行）
- [x] `image_refs` の数と一致しないプレースホルダーは警告を stderr に出力し、そのまま残す
- [x] ページ間のセパレータとして `---`（水平線）を `converter.py` が挿入する
- [x] `OCRTimeoutError` をキャッチして該当ページをスキップし、警告を stderr に出力する

### Step 9: CLIエントリーポイント (`main.py`)
- [x] **[Red]** CLI オプション・エラーハンドリングを検証するテストを先に作成
- [x] 引数: 入力PDFパス、出力ディレクトリ（省略時は `./output`）
- [x] 複数ファイルの一括処理対応
- [x] 処理進捗の表示

### Step 10: 動作確認
- [ ] Claudeバックエンドで変換確認
- [ ] Tesseractバックエンドで変換確認
- [ ] Markdown出力の品質確認

## 出力ファイル構成

```
output/
└── {入力ファイル名}/
    ├── {入力ファイル名}.md   # 変換済みMarkdown
    └── images/
        ├── page01_img01.png
        ├── page03_img01.png
        └── ...
```

## 今後の拡張候補（スコープ外）

- 新しいOCRバックエンドの追加（Gemini Vision等）はアダプターを1つ追加するだけで対応可能
- Markdown → PDF変換（pandoc連携）
- GUI対応

# img2txt-pdf 実装計画

## 概要

イメージスキャンされたPDFファイルを、Claude Vision APIを使ってMarkdownテキストに変換するCLIツール。

## 要件

- 対象: 日本語書類（表・画像含む）、20ページ程度 × 5ファイル
- 出力: Markdown（表・見出し構造を保持）
- 画像: PDF内の埋め込み画像を別途抽出して保存
- 精度優先（コストよりも正確な変換を優先）

## 技術スタック

| 役割 | 採用技術 | 理由 |
|---|---|---|
| パッケージ管理 | uv | ユーザー指定 |
| Python バージョン | 3.13.2 | ユーザー環境 |
| PDF→ページ画像変換 | pypdfium2 | poppler不要・軽量 |
| PDF内画像抽出 | pypdfium2 | 同上 |
| OCR・構造化 | Claude Vision API (claude-opus-4-6) | 精度最優先 |
| CLIインターフェース | click | シンプルなCLI構築 |
| 環境変数管理 | python-dotenv | APIキー管理 |

## ディレクトリ構成

```
img2txt-pdf/
├── pyproject.toml
├── .env                  # APIキー（Gitには含めない）
├── .gitignore
├── PLAN.md               # 本ファイル
├── SPEC.md               # 仕様書
├── src/
│   └── img2txt_pdf/
│       ├── __init__.py
│       ├── main.py            # CLIエントリーポイント
│       ├── pdf_processor.py   # PDF→ページ画像変換
│       ├── image_extractor.py # PDF内埋め込み画像抽出
│       └── ocr.py             # Claude Vision API呼び出し・Markdown生成
└── output/               # デフォルト出力先（Gitには含めない）
```

## 実装ステップ

### Step 1: プロジェクト初期化
- [ ] `uv init` でプロジェクト作成
- [ ] `pyproject.toml` に依存関係を追加
- [ ] `.gitignore` を設定（`.env`, `output/`, `__pycache__/` 等）
- [ ] `.env` ファイルを作成し、APIキーを設定

### Step 2: PDF処理モジュール (`pdf_processor.py`)
- [ ] PDFを1ページずつ300 DPIの画像（PNG）に変換
- [ ] 変換した画像を一時ディレクトリに保存

### Step 3: 画像抽出モジュール (`image_extractor.py`)
- [ ] PDF内に埋め込まれた画像を抽出
- [ ] `output/{入力ファイル名}/images/` に連番で保存（例: `page03_img01.png`）
- [ ] 抽出した画像のページ番号と位置情報をメタデータとして保持

### Step 4: OCRモジュール (`ocr.py`)
- [ ] ページ画像をBase64エンコードしてClaude Vision APIへ送信
- [ ] 日本語・表・見出しを正確にMarkdownへ変換するプロンプト設計
- [ ] 抽出済み画像の参照パスをMarkdownに埋め込む
- [ ] レート制限・エラーハンドリング

### Step 5: CLIエントリーポイント (`main.py`)
- [ ] 引数: 入力PDFパス、出力ディレクトリ（省略時は `./output`）
- [ ] 複数ファイルの一括処理対応
- [ ] 処理進捗の表示

### Step 6: 動作確認
- [ ] テスト用PDFで変換確認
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

## Markdown出力イメージ

```markdown
# 第1章 概要

本書類は...

## 表1. 売上データ

| 項目 | Q1 | Q2 | Q3 |
|---|---|---|---|
| 売上高 | 100 | 120 | 115 |

![図1](images/page03_img01.png)
```

## 今後の拡張候補（スコープ外）

- Markdown → PDF変換（pandoc連携）
- GUI対応
- ローカルOCRモデルへの切り替えオプション

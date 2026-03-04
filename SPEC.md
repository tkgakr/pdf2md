# img2txt-pdf 仕様書

## 1. コマンドラインインターフェース

### 基本構文

```bash
uv run img2txt-pdf [OPTIONS] PDF_PATH [PDF_PATH ...]
```

### 引数・オプション

| 引数/オプション | 型 | 必須 | デフォルト | 説明 |
|---|---|---|---|---|
| `PDF_PATH` | パス | ✅ | - | 変換対象のPDFファイル（複数指定可） |
| `--output`, `-o` | パス | - | `./output` | 出力先ディレクトリ |
| `--dpi` | 整数 | - | `300` | ページ画像化の解像度 |
| `--model` | 文字列 | - | `claude-opus-4-6` | 使用するClaudeモデル |

### 使用例

```bash
# 単一ファイル
uv run img2txt-pdf document.pdf

# 複数ファイル・出力先指定
uv run img2txt-pdf -o ./results doc1.pdf doc2.pdf doc3.pdf

# 解像度指定
uv run img2txt-pdf --dpi 400 document.pdf
```

## 2. 処理フロー

```
入力: PDFファイル
  │
  ├─[1] PDF内埋め込み画像の抽出
  │       └─ output/{ファイル名}/images/ に保存
  │
  ├─[2] PDFを1ページずつ画像に変換（300 DPI）
  │       └─ 一時ディレクトリに保存（処理後に削除）
  │
  ├─[3] ページ画像をClaude Vision APIに送信
  │       └─ ページごとにMarkdownテキストを取得
  │
  ├─[4] 全ページのMarkdownを結合
  │       └─ 抽出済み画像への参照パスを埋め込む
  │
  └─[5] Markdownファイルを出力
          └─ output/{ファイル名}/{ファイル名}.md
```

## 3. 出力仕様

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
page{ページ番号2桁}_{連番2桁}.png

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
- ページ区切り: `---`（水平線）でページ境界を明示

### Markdownサンプル

```markdown
# 業務手順書

## 第1章 概要

本書類は...

---

## 第2章 手順

### 2.1 事前準備

以下の手順で準備を行う。

| 手順 | 担当 | 期限 |
|---|---|---|
| 申請書類の準備 | 担当者A | 3営業日前 |
| 承認依頼 | 上長 | 2営業日前 |

### 2.2 フロー図

![フロー図](images/page05_img01.png)

---
```

## 4. Claude Vision API 呼び出し仕様

### 使用モデル

`claude-opus-4-6`（デフォルト）

### プロンプト設計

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
- 画像・図表は `![説明文]({{IMAGE_PLACEHOLDER}})` のプレースホルダーで示す
- ページ番号・ヘッダー・フッターは除外する
- 読み取れない文字は `[判読不能]` と記載する
```

### リクエスト構造

```python
{
    "model": "claude-opus-4-6",
    "max_tokens": 4096,
    "messages": [
        {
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
                {
                    "type": "text",
                    "text": "<ユーザープロンプト>"
                }
            ]
        }
    ]
}
```

## 5. エラーハンドリング

| エラー種別 | 対処 |
|---|---|
| PDFファイルが見つからない | エラーメッセージを表示して終了 |
| APIキーが未設定 | `.env` の設定方法を案内して終了 |
| API レート制限 (429) | 指数バックオフで最大3回リトライ |
| API タイムアウト | エラーメッセージを表示・該当ページをスキップ |
| 画像抽出失敗 | 警告を表示してOCR処理は続行 |

## 6. 環境設定

### `.env` ファイル

```
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxx
```

### 依存パッケージ（`pyproject.toml`）

```toml
[project]
dependencies = [
    "anthropic>=0.49.0",
    "pypdfium2>=4.0.0",
    "click>=8.0.0",
    "python-dotenv>=1.0.0",
]
```

## 7. 非機能要件

- 1ページあたりの処理時間: 30秒以内を目安
- 一時ファイルは処理完了後に自動削除
- 処理中断時（Ctrl+C）でも一時ファイルは削除する
- 既存の出力ファイルは上書き確認なしで上書きする（初期実装）

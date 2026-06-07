# Scrapbox → Obsidian 移行ツール 設計書

- 日付: 2026-06-07
- 対象プロジェクト: Scrapbox(Cosense) `takumines`（全413ページ、公開プロジェクト）
- 移行先: Obsidian vault `knowledge_management`（iCloud同期）直下
  - パス: `/Users/takumines/Library/Mobile Documents/iCloud~md~obsidian/Documents/knowledge_management`

## 1. 目的とゴール

Scrapbox の全ページを、**ページ間リンク・タグによる関連性を保ったまま** Obsidian へ移行する。

成功基準:

1. 全ページが `{title}.md` として vault 直下に存在する（出力ファイル数 == エクスポートページ数）。
2. Scrapbox の `[ページ名]` リンクが Obsidian の `[[ページ名]]` として再現され、グラフビュー／バックリンクが機能する。
3. Scrapbox の `#タグ` が `[[タグ]]` wikilink として再現される。
4. 装飾・コードブロック・引用・画像・外部リンクが Markdown として可読な形で保持される。
5. 変換失敗・名前衝突が黙殺されず、ログに残る。

## 2. 設計判断（確定事項）

| 項目 | 決定 |
|---|---|
| データ取得方式 | **認証付き一括エクスポート**（B）。ブラウザでScrapboxにGoogleログイン後、chrome-devtools MCP で `https://scrapbox.io/api/page-data/export/takumines.json` を取得し `data/takumines.json` に保存 |
| 変換方式 | **自作Pythonスクリプト**（標準ライブラリのみ、依存ゼロ）。TDDで変換ルールを検証 |
| `#タグ` の扱い | `[[wikilink]]` に変換（グラフ/バックリンクへ完全反映） |
| 出力先 | vault 直下（`knowledge_management/` 直下。現状ほぼ空のため衝突リスクなし） |
| スタブページ | タイトルのみのページもそのまま移行（リンクハブを維持） |
| コード管理 | `~/dev/Python/scrapbox-to-obsidian/`（新規Gitリポジトリ） |

## 3. アーキテクチャ / データフロー

```
[Scrapbox]
  │ ① 認証付き一括エクスポート（chrome-devtools MCP）
  ▼
data/takumines.json   （pages[]: { title, lines[], created, updated, ... }）
  │ ② convert.py が読み込み
  ▼
ページごとにループ:
  - lines を走査して Scrapbox 記法 → Markdown へ変換
  - インライン: [link]→[[link]], #tag→[[tag]] など
  - frontmatter 生成（created / updated / source）
  ▼
③ {vault}/{安全化した title}.md を書き出し
  │ ④ 検証（件数 / リンク健全性 / 目視）
  ▼
Obsidian でグラフビュー・バックリンク確認
```

### コンポーネント

- `src/fetch.py` — エクスポートJSONの読み込み・基本バリデーション（pages配列の存在、必須フィールド）。取得自体は chrome-devtools MCP で行い、本スクリプトは保存済みJSONを入力とする。
- `src/convert.py` — 変換の中核。以下のサブユニットに分割:
  - `parse_indent(line)` — 先頭インデント（全角空白`　`/タブ/半角空白）を段数に変換
  - `convert_inline(text)` — インライン記法の変換（リンク・タグ・装飾・URL・画像・数式）
  - `convert_lines(lines)` — 行レベル変換（見出し・引用・code/tableブロック・箇条書きネスト）
  - `build_frontmatter(page)` — created/updated/source の YAML 生成
  - `safe_filename(title)` — ファイル名安全化（後述）
  - `convert_page(page) -> (filename, markdown)` — 1ページを変換
- `src/convert.py` の CLI エントリ — `--input`, `--vault`, `--dry-run` を受け、全ページを変換・書き出し、最後にサマリ（成功数 / 失敗数 / 衝突 / リンク統計）を出力。
- `tests/test_convert.py` — 変換ルールの単体テスト。

## 4. 変換ルール

### 4.1 行レベル

| Scrapbox | Markdown | 備考 |
|---|---|---|
| 先頭の `　` / タブ / 半角空白 | ネスト箇条書き `- ` | 1段 = 1インデント単位。非インデント行は段落 |
| `[*** 見出し]` 単独行 | `## 見出し` | 装飾サイズ大→H2 |
| `[** 見出し]` 単独行 | `### 見出し` | →H3 |
| `[* テキスト]`（単独行/インライン） | `**テキスト**` | 太字（見出しにしない） |
| `> 引用` | `> 引用` | そのまま |
| `code:lang` + 以降の深インデント行 | ` ```lang … ``` ` | コードブロック。言語名はそのまま付与 |
| `table:名前` + タブ区切り行 | Markdownテーブル | ヘッダ区切り `---` を補う |

### 4.2 インライン（関連性の要）

| Scrapbox | Markdown | 備考 |
|---|---|---|
| `[ページ名]` | `[[ページ名]]` | **リンク関係を保持** |
| `[ページ名#行ID]` | `[[ページ名]]` | 行アンカーは簡略化（Obsidianのブロック参照には変換しない） |
| `#タグ` | `[[タグ]]` | 確定方針どおり wikilink 化 |
| `[* 太字]` | `**太字**` | |
| `[/ 斜体]` | `*斜体*` | |
| `[- 取消線]` | `~~取消線~~` | |
| `[! 強調]` | `==強調==` | ハイライト（Obsidian対応） |
| `[リンク文字 https://url]` / `[https://url リンク文字]` | `[リンク文字](url)` | 外部リンク。URLの位置は前後どちらも許容 |
| `[https://….png/.jpg/.gif]` 等 / Gyazo | `![](url)` | 画像 |
| `[/icons/x.icon]` | 削除 | アイコン参照は除去 |
| `[$ 数式]` | `$数式$` | LaTeX |
| 裸のURL | そのまま | Obsidianが自動リンク |

### 4.3 変換の優先順位

1. コードブロック・tableブロックを先に切り出す（内部はインライン変換しない）。
2. 残りの行をインデント解析 → 行種別判定（見出し/引用/箇条書き）。
3. 各行のテキストに `convert_inline` を適用。
4. `convert_inline` 内ではブラケット記法を**長いパターンから順に**マッチ（`[/icons/...]`→外部リンク→装飾→内部リンク）し、誤変換を防ぐ。

### 4.4 frontmatter

```yaml
---
created: YYYY-MM-DD        # Scrapbox の created(UNIX秒)を変換
updated: YYYY-MM-DD        # Scrapbox の updated(UNIX秒)を変換
source: https://scrapbox.io/takumines/{URLエンコードしたtitle}
---
```

## 5. エラー処理・エッジケース

- **ファイル名安全化** (`safe_filename`):
  - `/ \ : * ? " < > |` および制御文字を全角または `-` へ置換。特に `/` はフォルダ生成を避けるため全角 `／` に置換。
  - 置換後タイトルが既存と衝突した場合は ` (2)` 等のサフィックスを付与し、衝突をログ出力。
  - **重要**: ファイル名を安全化しても、本文中の `[[ページ名]]` は元タイトルのままだとリンク切れになる。→ 安全化マッピング表を全ページ分先に構築し、`convert_inline` のリンク変換時にマッピングを適用してリンク先名を一致させる。
- **未知の装飾記法**: 既知パターンに該当しない `[...]` はブラケットを外してテキストを残す（黙って消さない）。
- **空ページ（スタブ）**: frontmatter + タイトル見出しのみで出力。
- **変換失敗ページ**: 例外を握り潰さず、ページタイトルとスタックを収集して処理継続。最後に失敗一覧をサマリ表示し、終了コードを非0にする。
- **冪等性**: 再実行で同じ入力から同じ出力になること（差分移行に備える）。既存ファイルは上書き（vaultが移行専用前提）。

## 6. テスト・検証方法

- **TDD**: `convert_inline` / `convert_lines` / `safe_filename` の各ルールを `tests/test_convert.py` で単体テスト。実データ（`ドメイン駆動設計をはじめようのまとめ`、`JWT`、`C2 ...`、`Context Map`(#DDD) 等）から採取した行をフィクスチャ化。
- **件数検証**: 出力 `.md` 数 == エクスポート pages 数。
- **リンク健全性チェック**: 全 `[[wikilink]]` のリンク先が実在ファイル名（安全化後）と一致するか検査するスクリプト。リンク切れ数を0に。
- **dry-run**: `--dry-run` で書き出さずサマリのみ表示し、本番前に確認。
- **目視**: Obsidianでグラフビュー／代表ページのバックリンクを確認。

## 7. 実行手順（概要）

1. `~/dev/Python/scrapbox-to-obsidian/` で作業。
2. ブラウザでScrapboxにGoogleログイン → chrome-devtools MCP でエクスポートJSONを取得し `data/takumines.json` に保存。
3. `python src/convert.py --input data/takumines.json --vault "<vault>" --dry-run` で確認。
4. 問題なければ `--dry-run` を外して本実行。
5. リンク健全性チェック → Obsidianで目視確認。

## 8. スコープ外（YAGNI）

- 行ID（`#行ID`）への精密なブロック参照変換（Obsidianのブロックidは付与しない）。
- 双方向の継続同期（今回はワンショット移行。差分再実行は冪等性で担保するに留める）。
- Scrapbox独自のプロジェクト内画像のローカルダウンロード（画像はURL参照のまま。必要なら別フェーズ）。

# Scrapbox → Obsidian 移行ツール 設計書

- 日付: 2026-06-07
- 種別: 汎用OSSツール（GitHub公開予定 / 第三者利用を想定）

## 0. 公開方針 — 個人情報をGit管理外にする

本ツールはGitHubで公開し、他者も利用する。そのため**個人を特定し得る情報・個人の知識データは一切リポジトリに含めない**。

| 個人情報 | 扱い |
|---|---|
| Scrapbox/Cosense プロジェクト名 | 設定値（CLI引数 or `config.json`）。リポジトリにハードコードしない |
| Obsidian vault の絶対パス | 設定値。コミットしない |
| エクスポートした知識データ（JSON） | `data/*.json` を `.gitignore`。コミットしない |
| 実際のページ内容 | テストfixtureには使わない。fixtureは**合成サンプル**のみ |
| ローカル作業メモ | `NOTES.local.md` を `.gitignore` |

コミットされる設定はテンプレート `config.example.json` のみ（プレースホルダ値）。実値は `config.json`（gitignore）に置く。

## 1. 目的とゴール

任意の Scrapbox(Cosense) プロジェクトを、**ページ間リンク・タグによる関連性を保ったまま** 任意の Obsidian vault へ移行する。

成功基準:

1. 全ページが `{title}.md` として出力先 vault に存在する（出力ファイル数 == エクスポートページ数）。
2. Scrapbox の `[ページ名]` リンクが Obsidian の `[[ページ名]]` として再現され、グラフビュー／バックリンクが機能する。
3. Scrapbox の `#タグ` が `[[タグ]]` wikilink として再現される（`tag_style` 設定で切替可能）。
4. 装飾・コードブロック・引用・画像・外部リンクが Markdown として可読な形で保持される。
5. 変換失敗・名前衝突が黙殺されず、ログに残る。
6. リポジトリに個人情報・個人の知識データが含まれない（§0）。

## 2. 設計判断（確定事項）

| 項目 | 決定 |
|---|---|
| データ取得方式 | **認証付き一括エクスポート**。利用者がブラウザでScrapboxにログインし `https://scrapbox.io/api/page-data/export/{project}.json` を取得して `data/{project}.json` に保存（取得手順はREADMEに記載。ツール本体は保存済みJSONを入力とする） |
| 変換方式 | **自作Pythonスクリプト**（標準ライブラリのみ、依存ゼロ）。TDDで変換ルールを検証 |
| 設定の与え方 | CLI引数を最優先、無指定時は `config.json`（gitignore）、それも無ければエラー/デフォルト。`config.example.json` をテンプレとしてコミット |
| `#タグ` の扱い | デフォルト `[[wikilink]]` 化（`tag_style: "wikilink" | "hashtag" | "both"` で切替可能） |
| スタブページ | タイトルのみのページもそのまま移行（リンクハブを維持） |

## 3. アーキテクチャ / データフロー

```
[Scrapbox]
  │ ① 利用者が認証付きエクスポート（手順はREADME）
  ▼
data/{project}.json   （pages[]: { title, lines[], created, updated, ... }） ※gitignore
  │ ② convert.py が読み込み（設定: CLI > config.json）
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

- `src/config.py` — 設定の解決。CLI引数 > `config.json` > 組み込みデフォルト の優先順で `Config`（project / input / vault / tag_style / dry_run）を構築。vault・input未指定はエラー。
- `src/loader.py` — エクスポートJSONの読み込み・基本バリデーション（`pages` 配列の存在、必須フィールド）。
- `src/convert.py` — 変換の中核。以下のサブユニットに分割:
  - `parse_indent(line)` — 先頭インデント（全角空白 `　` / タブ / 半角空白）を段数に変換
  - `convert_inline(text, name_map, tag_style)` — インライン記法の変換（リンク・タグ・装飾・URL・画像・数式）
  - `convert_lines(lines, ...)` — 行レベル変換（見出し・引用・code/tableブロック・箇条書きネスト）
  - `build_frontmatter(page, project)` — created/updated/source の YAML 生成
  - `safe_filename(title)` — ファイル名安全化（後述）
  - `convert_page(page, name_map, config) -> (filename, markdown)` — 1ページを変換
- `src/cli.py`（エントリポイント） — 設定を解決し、全ページを変換・書き出し、最後にサマリ（成功数 / 失敗数 / 衝突 / リンク統計）を出力。`--dry-run` 対応。
- `tests/` — 変換ルールの単体テスト（**合成サンプルのみ**）。

## 4. 変換ルール

### 4.1 行レベル

| Scrapbox | Markdown | 備考 |
|---|---|---|
| 先頭の `　` / タブ / 半角空白 | ネスト箇条書き `- ` | 1段 = 1インデント単位。非インデント行は段落 |
| `[*** 見出し]` 単独行 | `## 見出し` | 装飾サイズ大→H2 |
| `[** 見出し]` 単独行 | `### 見出し` | →H3 |
| `[* テキスト]`（インライン） | `**テキスト**` | 太字（見出しにしない） |
| `> 引用` | `> 引用` | そのまま |
| `code:lang` + 以降の深インデント行 | ` ```lang … ``` ` | コードブロック。言語名はそのまま付与 |
| `table:名前` + タブ区切り行 | Markdownテーブル | ヘッダ区切り `---` を補う |

### 4.2 インライン（関連性の要）

| Scrapbox | Markdown | 備考 |
|---|---|---|
| `[ページ名]` | `[[ページ名]]` | **リンク関係を保持** |
| `[ページ名#行ID]` | `[[ページ名]]` | 行アンカーは簡略化 |
| `#タグ` | `[[タグ]]` | デフォルト。`tag_style` で `#タグ` 維持や両方併用も可 |
| `[* 太字]` | `**太字**` | |
| `[/ 斜体]` | `*斜体*` | |
| `[- 取消線]` | `~~取消線~~` | |
| `[! 強調]` | `==強調==` | ハイライト |
| `[文字 https://url]` / `[https://url 文字]` | `[文字](url)` | 外部リンク。URLの位置は前後どちらも許容 |
| `[https://….png/.jpg/.gif]` / Gyazo | `![](url)` | 画像 |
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
created: YYYY-MM-DD                       # Scrapbox の created(UNIX秒)を変換
updated: YYYY-MM-DD                       # Scrapbox の updated(UNIX秒)を変換
source: https://scrapbox.io/{project}/{URLエンコードしたtitle}
---
```

`{project}` は設定値から注入する（ハードコードしない）。

## 5. エラー処理・エッジケース

- **ファイル名安全化** (`safe_filename`):
  - `/ \ : * ? " < > |` および制御文字を全角または `-` へ置換。特に `/` はフォルダ生成を避けるため全角 `／` に置換。
  - 置換後タイトルが既存と衝突した場合は ` (2)` 等のサフィックスを付与し、衝突をログ出力。
  - **重要**: ファイル名を安全化しても、本文中の `[[ページ名]]` は元タイトルのままだとリンク切れになる。→ 安全化マッピング表（元title→安全title）を全ページ分先に構築し、`convert_inline` のリンク変換時に適用してリンク先名を一致させる。
- **未知の装飾記法**: 既知パターンに該当しない `[...]` はブラケットを外してテキストを残す（黙って消さない）。
- **空ページ（スタブ）**: frontmatter + タイトル見出しのみで出力（リンクハブを維持）。
- **変換失敗ページ**: 例外を握り潰さず、ページタイトルとスタックを収集して処理継続。最後に失敗一覧をサマリ表示し、終了コードを非0にする。
- **冪等性**: 同じ入力から同じ出力（差分移行に備える）。既存ファイルは上書き（移行先vaultが移行専用である前提。READMEで明記）。
- **設定未指定**: vault / input が未解決ならエラーメッセージを出して終了（個人パスをデフォルトに埋め込まない）。

## 6. テスト・検証方法

- **TDD**: `convert_inline` / `convert_lines` / `safe_filename` / `config` の各ルールを単体テスト。
  - **fixtureは合成サンプルのみ**（個人の実メモは使わない）。例: `[サンプルページ]`, `#サンプルタグ`, `code:python` ブロック, 多段インデント, 画像URL, 外部リンク, ファイル名に不正文字を含むタイトル など、各記法を網羅する人工データ。
- **件数検証**: 出力 `.md` 数 == エクスポート pages 数。
- **リンク健全性チェック**: 全 `[[wikilink]]` のリンク先が実在ファイル名（安全化後）と一致するか検査。リンク切れ数を0に。
- **dry-run**: `--dry-run` で書き出さずサマリのみ表示し、本番前に確認。
- **目視**: Obsidianでグラフビュー／代表ページのバックリンクを確認。

## 7. 利用手順（README向け / 第三者も再現可能）

1. `config.example.json` をコピーして `config.json` を作成し、`project` と `vault` を自分の値に編集（`config.json` はgitignore）。
2. ブラウザでScrapbox(Cosense)にログイン → `https://scrapbox.io/api/page-data/export/{project}.json` を取得し `data/{project}.json` に保存。
3. `python -m src.cli --dry-run` で件数・リンク統計を確認。
4. 問題なければ `python -m src.cli` で本実行。
5. リンク健全性チェック → Obsidianで目視確認。

## 8. スコープ外（YAGNI）

- 行ID（`#行ID`）への精密なブロック参照変換。
- 双方向の継続同期（ワンショット移行。差分再実行は冪等性で担保するに留める）。
- プロジェクト内画像のローカルダウンロード（画像はURL参照のまま）。
- エクスポートJSONの自動取得（認証が絡むため手動取得。ツールは保存済みJSONを入力とする）。

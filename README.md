# scrapbox-to-obsidian

Scrapbox（Cosense）プロジェクト `takumines` の全ページを、ページ間リンク・タグの関連性を保ったまま Obsidian vault へ移行するツール。

## 概要

- **取得**: Scrapbox の認証付き一括エクスポート（`/api/page-data/export/{project}.json`）でJSONを取得し `data/takumines.json` に保存
- **変換**: `src/convert.py` が Scrapbox 記法 → Markdown へ変換。`[link]`→`[[wikilink]]`、`#tag`→`[[tag]]` に変換して関連性を保持
- **出力**: Obsidian vault 直下に `{title}.md` を書き出し

詳細な設計は [`docs/superpowers/specs/2026-06-07-scrapbox-to-obsidian-design.md`](docs/superpowers/specs/2026-06-07-scrapbox-to-obsidian-design.md) を参照。

## 使い方

```bash
# 1. data/takumines.json を配置（認証付きエクスポート）
# 2. 変換してvaultへ書き出し
python src/convert.py --input data/takumines.json --vault "<vault path>"

# テスト
python -m pytest tests/
```

# scrapbox-to-obsidian

Scrapbox（Cosense）プロジェクトを、**ページ間リンク・タグの関連性を保ったまま** Obsidian vault へ移行する CLI ツール。

- `[ページ名]` → `[[ページ名]]`（Obsidianのリンク/バックリンク/グラフビューに反映）
- `#タグ` → `[[タグ]]`（`tag_style` で挙動を切替可能）
- 装飾・コードブロック・引用・画像・外部リンクを Markdown へ変換

依存は Python 標準ライブラリのみ。

## セットアップ

```bash
cp config.example.json config.json
# config.json を編集（project と vault を自分の値に）
```

`config.json` と `data/*.json`（あなたの知識データ）は `.gitignore` 済みで、コミットされません。

## エクスポートの取得

ブラウザで Scrapbox(Cosense) にログインした状態で、以下を取得して `data/{project}.json` に保存します。

```
https://scrapbox.io/api/page-data/export/{project}.json
```

## 実行

```bash
# まずは dry-run（書き出さず件数・リンク統計のみ表示）
python -m src.cli --dry-run

# 本実行
python -m src.cli

# CLI引数で設定を上書きも可能
python -m src.cli --project myproj --input data/myproj.json --vault "/path/to/vault"
```

## テスト

```bash
python -m unittest discover -s tests -v
```

## 設計

詳細は [`docs/superpowers/specs/2026-06-07-scrapbox-to-obsidian-design.md`](docs/superpowers/specs/2026-06-07-scrapbox-to-obsidian-design.md) を参照。

## ライセンス

MIT（予定）

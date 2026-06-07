# Scrapbox → Obsidian 移行ツール Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Scrapbox(Cosense)のエクスポートJSONを読み、ページ間リンク・タグの関連性を保ったままObsidian vault用のMarkdownファイル群へ変換するCLIツールを作る。

**Architecture:** 設定解決(`config.py`) → エクスポートJSON読込(`loader.py`) → 記法変換(`convert.py`) → 書き出し+検証(`cli.py`) の4層。変換は純粋関数の集合で、各関数を単体テストする。`[link]`→`[[wikilink]]`、`#tag`→`[[tag]]` への変換でObsidianのバックリンク/グラフビューに関連性を反映する。

**Tech Stack:** Python 3.13、標準ライブラリのみ（`unittest`, `argparse`, `json`, `re`, `urllib`, `datetime`, `pathlib`）。外部依存なし。

**設計書:** `docs/superpowers/specs/2026-06-07-scrapbox-to-obsidian-design.md`

## ファイル構成

| ファイル | 責務 |
|---|---|
| `src/__init__.py` | パッケージ化（空） |
| `src/config.py` | 設定の解決（CLI > config.json > デフォルト）。`Config` dataclass |
| `src/loader.py` | エクスポートJSONの読込・バリデーション・`lines`正規化 |
| `src/convert.py` | 変換の中核（`safe_filename`, `build_name_map`, `parse_indent`, `convert_inline`, `convert_lines`, `build_frontmatter`, `convert_page`） |
| `src/cli.py` | エントリポイント。全ページ変換・書き出し・サマリ・リンク健全性 |
| `tests/__init__.py` | テストパッケージ化（空） |
| `tests/test_config.py` | 設定解決のテスト |
| `tests/test_loader.py` | 読込・正規化のテスト |
| `tests/test_convert.py` | 変換ルールのテスト（**合成サンプルのみ**） |
| `tests/test_cli.py` | 一時vaultへの書き出し統合テスト（合成エクスポートJSON使用） |

**テスト実行コマンド（共通）:** `python -m unittest discover -s tests -v`

---

### Task 1: パッケージ雛形と設定解決（config.py）

**Files:**
- Create: `src/__init__.py`
- Create: `tests/__init__.py`
- Create: `src/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: 空のパッケージファイルを作成**

`src/__init__.py` と `tests/__init__.py` を空ファイルとして作成する。

```bash
: > src/__init__.py
: > tests/__init__.py
```

- [ ] **Step 2: 失敗するテストを書く**

`tests/test_config.py`:

```python
import unittest
from src.config import Config, resolve_config


class TestResolveConfig(unittest.TestCase):
    def test_cli_overrides_file(self):
        cfg = resolve_config(
            cli={"project": "cli-proj", "input": None, "vault": None,
                 "tag_style": None, "dry_run": False},
            file_cfg={"project": "file-proj", "input": "data/x.json",
                      "vault": "/v", "tag_style": "hashtag"},
        )
        self.assertEqual(cfg.project, "cli-proj")   # CLI優先
        self.assertEqual(cfg.input, "data/x.json")  # CLI未指定→file
        self.assertEqual(cfg.vault, "/v")
        self.assertEqual(cfg.tag_style, "hashtag")
        self.assertFalse(cfg.dry_run)

    def test_default_tag_style_is_wikilink(self):
        cfg = resolve_config(
            cli={"project": "p", "input": "i", "vault": "v",
                 "tag_style": None, "dry_run": True},
            file_cfg={},
        )
        self.assertEqual(cfg.tag_style, "wikilink")
        self.assertTrue(cfg.dry_run)

    def test_missing_required_raises(self):
        with self.assertRaises(ValueError):
            resolve_config(
                cli={"project": None, "input": None, "vault": None,
                     "tag_style": None, "dry_run": False},
                file_cfg={},
            )


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 3: テストが失敗することを確認**

Run: `python -m unittest tests.test_config -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'src.config'`）

- [ ] **Step 4: 最小実装を書く**

`src/config.py`:

```python
import argparse
import json
import os
from dataclasses import dataclass


@dataclass
class Config:
    project: str
    input: str
    vault: str
    tag_style: str = "wikilink"
    dry_run: bool = False


def resolve_config(cli: dict, file_cfg: dict) -> Config:
    """CLI引数 > config.json > デフォルト の優先順で設定を解決する。"""
    def pick(key, default=None):
        v = cli.get(key)
        if v is not None:
            return v
        return file_cfg.get(key, default)

    project = pick("project", "") or ""
    input_path = pick("input")
    vault = pick("vault")
    tag_style = pick("tag_style", "wikilink") or "wikilink"
    dry_run = bool(cli.get("dry_run"))

    missing = [name for name, val in (("input", input_path), ("vault", vault)) if not val]
    if missing:
        raise ValueError(
            "設定が不足しています: " + ", ".join(missing)
            + "。config.json を作成するか CLI 引数で指定してください。"
        )
    return Config(project=project, input=input_path, vault=vault,
                  tag_style=tag_style, dry_run=dry_run)


def load_config(argv=None) -> Config:
    """argparse でCLIを読み、config.json をマージして Config を返す。"""
    parser = argparse.ArgumentParser(description="Scrapbox→Obsidian 移行ツール")
    parser.add_argument("--project")
    parser.add_argument("--input")
    parser.add_argument("--vault")
    parser.add_argument("--tag-style", dest="tag_style",
                        choices=["wikilink", "hashtag", "both"])
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true")
    args = parser.parse_args(argv)

    file_cfg = {}
    if os.path.exists(args.config):
        with open(args.config, encoding="utf-8") as f:
            file_cfg = json.load(f)

    cli = {
        "project": args.project,
        "input": args.input,
        "vault": args.vault,
        "tag_style": args.tag_style,
        "dry_run": args.dry_run,
    }
    return resolve_config(cli, file_cfg)
```

- [ ] **Step 5: テストが通ることを確認**

Run: `python -m unittest tests.test_config -v`
Expected: PASS（3 tests OK）

- [ ] **Step 6: コミット**

```bash
git add src/__init__.py tests/__init__.py src/config.py tests/test_config.py
git commit -m "feat: 設定解決(config.py)を追加"
```

---

### Task 2: エクスポートJSONの読込と正規化（loader.py）

**Files:**
- Create: `src/loader.py`
- Test: `tests/test_loader.py`

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_loader.py`:

```python
import json
import os
import tempfile
import unittest

from src.loader import load_pages, normalize_lines


class TestLoader(unittest.TestCase):
    def _write(self, obj):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        self.addCleanup(os.remove, path)
        return path

    def test_load_pages_returns_list(self):
        path = self._write({"pages": [{"title": "A"}, {"title": "B"}]})
        pages = load_pages(path)
        self.assertEqual(len(pages), 2)
        self.assertEqual(pages[0]["title"], "A")

    def test_load_pages_invalid_raises(self):
        path = self._write({"foo": "bar"})
        with self.assertRaises(ValueError):
            load_pages(path)

    def test_normalize_lines_from_strings(self):
        page = {"title": "A", "lines": ["A", "line2"]}
        self.assertEqual(normalize_lines(page), ["A", "line2"])

    def test_normalize_lines_from_objects(self):
        page = {"title": "A", "lines": [{"text": "A"}, {"text": "line2"}]}
        self.assertEqual(normalize_lines(page), ["A", "line2"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: テストが失敗することを確認**

Run: `python -m unittest tests.test_loader -v`
Expected: FAIL（`No module named 'src.loader'`）

- [ ] **Step 3: 最小実装を書く**

`src/loader.py`:

```python
import json


def load_pages(path: str) -> list:
    """エクスポートJSONを読み、pages配列を返す。不正なら ValueError。"""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    pages = data.get("pages")
    if not isinstance(pages, list):
        raise ValueError("不正なエクスポートJSON: 'pages' 配列が見つかりません")
    return pages


def normalize_lines(page: dict) -> list:
    """page['lines'] を文字列リストへ正規化する。

    Scrapboxのエクスポート形式では lines が文字列のリスト、
    個別ページAPIでは {'text': ...} オブジェクトのリストになる。両対応。
    """
    out = []
    for ln in page.get("lines", []):
        if isinstance(ln, str):
            out.append(ln)
        elif isinstance(ln, dict):
            out.append(ln.get("text", ""))
    return out
```

- [ ] **Step 4: テストが通ることを確認**

Run: `python -m unittest tests.test_loader -v`
Expected: PASS（4 tests OK）

- [ ] **Step 5: コミット**

```bash
git add src/loader.py tests/test_loader.py
git commit -m "feat: エクスポートJSON読込と行正規化(loader.py)を追加"
```

---

### Task 3: ファイル名安全化と名前マップ（convert.py 第1段）

**Files:**
- Create: `src/convert.py`
- Test: `tests/test_convert.py`

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_convert.py`:

```python
import unittest

from src.convert import safe_filename, build_name_map


class TestSafeFilename(unittest.TestCase):
    def test_replaces_slash_with_fullwidth(self):
        self.assertEqual(safe_filename("a/b"), "a／b")

    def test_replaces_other_invalid_chars(self):
        self.assertEqual(safe_filename('a:b*c?d"e<f>g|h\\i'),
                         "a：b＊c？d＂e＜f＞g｜h＼i")

    def test_empty_becomes_untitled(self):
        self.assertEqual(safe_filename("   "), "untitled")


class TestBuildNameMap(unittest.TestCase):
    def test_maps_every_title(self):
        pages = [{"title": "Foo"}, {"title": "Bar/Baz"}]
        nm = build_name_map(pages)
        self.assertEqual(nm["Foo"], "Foo")
        self.assertEqual(nm["Bar/Baz"], "Bar／Baz")

    def test_resolves_collisions(self):
        # 安全化後に衝突する2タイトル（大文字小文字違い）
        pages = [{"title": "API"}, {"title": "api"}]
        nm = build_name_map(pages)
        self.assertNotEqual(nm["API"], nm["api"])  # 別ファイル名になる


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: テストが失敗することを確認**

Run: `python -m unittest tests.test_convert -v`
Expected: FAIL（`No module named 'src.convert'`）

- [ ] **Step 3: 最小実装を書く**

`src/convert.py`（新規作成。先頭にimportとこの2関数）:

```python
import re
import urllib.parse
from datetime import datetime, timezone

_INVALID = {
    "/": "／", "\\": "＼", ":": "：", "*": "＊", "?": "？",
    '"': "＂", "<": "＜", ">": "＞", "|": "｜",
}


def safe_filename(title: str) -> str:
    """Obsidian/macOSで安全なファイル名へ変換する（拡張子なし）。"""
    name = title
    for bad, good in _INVALID.items():
        name = name.replace(bad, good)
    name = "".join(c if ord(c) >= 32 else " " for c in name)
    name = name.strip()
    return name or "untitled"


def build_name_map(pages: list) -> dict:
    """元タイトル -> 安全化ファイル名（拡張子なし）のマップを作る。

    安全化後に衝突する場合は ' (2)' などのサフィックスで一意化する。
    本文中の [[link]] のリンク先名をこのマップで一致させ、リンク切れを防ぐ。
    """
    used = {}          # lower(candidate) -> original title
    name_map = {}
    for page in pages:
        title = page.get("title", "")
        base = safe_filename(title)
        candidate = base
        n = 2
        while candidate.lower() in used and used[candidate.lower()] != title:
            candidate = f"{base} ({n})"
            n += 1
        used[candidate.lower()] = title
        name_map[title] = candidate
    return name_map
```

- [ ] **Step 4: テストが通ることを確認**

Run: `python -m unittest tests.test_convert -v`
Expected: PASS（5 tests OK）

- [ ] **Step 5: コミット**

```bash
git add src/convert.py tests/test_convert.py
git commit -m "feat: ファイル名安全化と名前マップを追加"
```

---

### Task 4: インデント解析（parse_indent）

**Files:**
- Modify: `src/convert.py`（関数追加）
- Test: `tests/test_convert.py`（テストクラス追加）

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_convert.py` の末尾（`if __name__` より前）にクラスを追加:

```python
class TestParseIndent(unittest.TestCase):
    def test_no_indent(self):
        from src.convert import parse_indent
        self.assertEqual(parse_indent("hello"), (0, "hello"))

    def test_halfwidth_space(self):
        from src.convert import parse_indent
        self.assertEqual(parse_indent(" hello"), (1, "hello"))

    def test_fullwidth_then_tab(self):
        from src.convert import parse_indent
        # 全角スペース + タブ = 深さ2
        self.assertEqual(parse_indent("　\thello"), (2, "hello"))
```

- [ ] **Step 2: テストが失敗することを確認**

Run: `python -m unittest tests.test_convert.TestParseIndent -v`
Expected: FAIL（`cannot import name 'parse_indent'`）

- [ ] **Step 3: 最小実装を書く**

`src/convert.py` に追加:

```python
def parse_indent(line: str):
    """先頭インデント(全角スペース/タブ/半角スペース)を段数に変換。

    戻り値: (深さ, インデント除去後テキスト)
    """
    i = 0
    while i < len(line) and line[i] in ("　", "\t", " "):
        i += 1
    return i, line[i:]
```

- [ ] **Step 4: テストが通ることを確認**

Run: `python -m unittest tests.test_convert.TestParseIndent -v`
Expected: PASS（3 tests OK）

- [ ] **Step 5: コミット**

```bash
git add src/convert.py tests/test_convert.py
git commit -m "feat: インデント解析(parse_indent)を追加"
```

---

### Task 5: インライン記法変換（convert_inline）

**Files:**
- Modify: `src/convert.py`（関数追加）
- Test: `tests/test_convert.py`（テストクラス追加）

リンク・タグ・装飾・外部リンク・画像・アイコン・数式を1つの関数で扱う。

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_convert.py` に追加:

```python
class TestConvertInline(unittest.TestCase):
    def _c(self, text, name_map=None, tag_style="wikilink"):
        from src.convert import convert_inline
        return convert_inline(text, name_map or {}, tag_style)

    def test_internal_link(self):
        self.assertEqual(self._c("see [Page Name] here"),
                         "see [[Page Name]] here")

    def test_internal_link_uses_name_map(self):
        self.assertEqual(self._c("[a/b]", {"a/b": "a／b"}), "[[a／b]]")

    def test_internal_link_strips_line_anchor(self):
        self.assertEqual(self._c("[Page#671b0a]"), "[[Page]]")

    def test_hashtag_to_wikilink(self):
        self.assertEqual(self._c("foo #DDD bar"), "foo [[DDD]] bar")

    def test_hashtag_style_hashtag(self):
        self.assertEqual(self._c("#DDD", tag_style="hashtag"), "#DDD")

    def test_hashtag_style_both(self):
        self.assertEqual(self._c("#DDD", tag_style="both"), "#DDD [[DDD]]")

    def test_url_fragment_not_treated_as_tag(self):
        # URL中の #fragment はタグにしない（前が空白でない）
        self.assertEqual(self._c("https://x.com/a#b"), "https://x.com/a#b")

    def test_bold(self):
        self.assertEqual(self._c("[* strong]"), "**strong**")

    def test_italic(self):
        self.assertEqual(self._c("[/ em]"), "*em*")

    def test_strike(self):
        self.assertEqual(self._c("[- del]"), "~~del~~")

    def test_highlight(self):
        self.assertEqual(self._c("[! hi]"), "==hi==")

    def test_external_link_label_first(self):
        self.assertEqual(self._c("[jwt.io https://jwt.io/]"),
                         "[jwt.io](https://jwt.io/)")

    def test_external_link_url_first(self):
        self.assertEqual(self._c("[https://jwt.io/ jwt.io]"),
                         "[jwt.io](https://jwt.io/)")

    def test_image(self):
        self.assertEqual(self._c("[https://example.com/x.png]"),
                         "![](https://example.com/x.png)")

    def test_icon_removed(self):
        self.assertEqual(self._c("[/icons/GitHub_2.icon] hi"), " hi")

    def test_formula(self):
        self.assertEqual(self._c("[$ x^2]"), "$x^2$")
```

- [ ] **Step 2: テストが失敗することを確認**

Run: `python -m unittest tests.test_convert.TestConvertInline -v`
Expected: FAIL（`cannot import name 'convert_inline'`）

- [ ] **Step 3: 最小実装を書く**

`src/convert.py` に追加:

```python
_IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")
_URL_RE = re.compile(r"https?://[^\s\]]+")
_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_TAG_RE = re.compile(r"(^|\s)#([^\s#]+)")


def _convert_tag(tag: str, tag_style: str) -> str:
    if tag_style == "hashtag":
        return "#" + tag
    if tag_style == "both":
        return f"#{tag} [[{tag}]]"
    return f"[[{tag}]]"


def _convert_bracket(inner: str, name_map: dict) -> str:
    # アイコン参照は除去
    if re.match(r"^/.*\.icon$", inner):
        return ""
    # 数式
    if inner.startswith("$ "):
        return f"${inner[2:].strip()}$"
    # 装飾: * (太字), / (斜体), - (取消線), ! (ハイライト)
    m = re.match(r"^(\*+|/|-|!)\s+(.+)$", inner)
    if m:
        sym, body = m.group(1), m.group(2)
        if sym.startswith("*"):
            return f"**{body}**"
        if sym == "/":
            return f"*{body}*"
        if sym == "-":
            return f"~~{body}~~"
        if sym == "!":
            return f"=={body}=="
    # 外部リンク（URLを含む）
    urls = _URL_RE.findall(inner)
    if urls:
        url = urls[0]
        label = inner.replace(url, "").strip()
        if not label:
            if url.lower().endswith(_IMAGE_EXT):
                return f"![]({url})"
            return url
        return f"[{label}]({url})"
    # 内部リンク（行アンカー #... は除去）
    target = inner.split("#", 1)[0].strip() or inner.strip()
    mapped = name_map.get(target, target)
    return f"[[{mapped}]]"


def convert_inline(text: str, name_map: dict = None, tag_style: str = "wikilink") -> str:
    """1行ぶんのインライン記法を Markdown へ変換する。"""
    name_map = name_map or {}
    text = _BRACKET_RE.sub(lambda m: _convert_bracket(m.group(1), name_map), text)
    text = _TAG_RE.sub(lambda m: m.group(1) + _convert_tag(m.group(2), tag_style), text)
    return text
```

- [ ] **Step 4: テストが通ることを確認**

Run: `python -m unittest tests.test_convert.TestConvertInline -v`
Expected: PASS（17 tests OK）

- [ ] **Step 5: コミット**

```bash
git add src/convert.py tests/test_convert.py
git commit -m "feat: インライン記法変換(convert_inline)を追加"
```

---

### Task 6: 行レベル変換（convert_lines）

**Files:**
- Modify: `src/convert.py`（関数追加）
- Test: `tests/test_convert.py`（テストクラス追加）

見出し・引用・箇条書きネスト・空行・コードブロック・テーブルを扱う。

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_convert.py` に追加:

```python
class TestConvertLines(unittest.TestCase):
    def _c(self, lines, name_map=None, tag_style="wikilink"):
        from src.convert import convert_lines
        return convert_lines(lines, name_map or {}, tag_style)

    def test_heading_levels(self):
        out = self._c(["[*** Big]", "[** Mid]", "[* Bold]"])
        self.assertEqual(out, "## Big\n### Mid\n**Bold**")

    def test_quote(self):
        self.assertEqual(self._c(["> hi [Page]"]), "> hi [[Page]]")

    def test_nested_bullets(self):
        out = self._c([" a", "　\tb"])
        self.assertEqual(out, "- a\n  - b")

    def test_blank_line(self):
        self.assertEqual(self._c(["a", "", "b"]), "a\n\nb")

    def test_code_block(self):
        lines = ["code:python", " print(1)", " x = 2", "after"]
        out = self._c(lines)
        self.assertEqual(out, "```python\nprint(1)\nx = 2\n```\nafter")

    def test_table(self):
        lines = ["table:t", " h1\th2", " a\tb"]
        out = self._c(lines)
        self.assertEqual(
            out,
            "| h1 | h2 |\n| --- | --- |\n| a | b |",
        )
```

- [ ] **Step 2: テストが失敗することを確認**

Run: `python -m unittest tests.test_convert.TestConvertLines -v`
Expected: FAIL（`cannot import name 'convert_lines'`）

- [ ] **Step 3: 最小実装を書く**

`src/convert.py` に追加:

```python
def _strip_one_level(line: str, base_depth: int) -> str:
    """code/tableブロック内の行から (base_depth+1) 段ぶんのインデントを除去。"""
    i = 0
    while i < len(line) and i <= base_depth and line[i] in ("　", "\t", " "):
        i += 1
    return line[i:]


def _render_table(rows: list) -> list:
    if not rows:
        return []
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |",
           "| " + " | ".join(["---"] * width) + " |"]
    for r in rows[1:]:
        out.append("| " + " | ".join(r) + " |")
    return out


def convert_lines(lines: list, name_map: dict = None, tag_style: str = "wikilink") -> str:
    """ページ本文(行のリスト)を Markdown 文字列へ変換する。"""
    name_map = name_map or {}
    out = []
    i = 0
    n = len(lines)
    while i < n:
        depth, text = parse_indent(lines[i])

        # コードブロック: code:lang + 以降の深インデント行
        m = re.match(r"^code:(.*)$", text)
        if m:
            lang = m.group(1).strip()
            i += 1
            code = []
            while i < n:
                d2, _ = parse_indent(lines[i])
                if lines[i].strip() == "" or d2 > depth:
                    code.append(_strip_one_level(lines[i], depth))
                    i += 1
                else:
                    break
            out.append("```" + lang)
            out.extend(code)
            out.append("```")
            continue

        # テーブル: table:name + 以降の深インデント・タブ区切り行
        m = re.match(r"^table:(.*)$", text)
        if m:
            i += 1
            rows = []
            while i < n:
                d2, t2 = parse_indent(lines[i])
                if d2 > depth and lines[i].strip() != "":
                    rows.append(t2.split("\t"))
                    i += 1
                else:
                    break
            out.extend(_render_table(rows))
            continue

        # 空行
        if text.strip() == "":
            out.append("")
            i += 1
            continue

        # 見出し（行全体が装飾ブラケット、非インデント時）
        m = re.match(r"^\[(\*+)\s+(.+)\]$", text)
        if m and depth == 0:
            stars = len(m.group(1))
            inner = convert_inline(m.group(2), name_map, tag_style)
            if stars >= 3:
                out.append(f"## {inner}")
            elif stars == 2:
                out.append(f"### {inner}")
            else:
                out.append(f"**{inner}**")
            i += 1
            continue

        # 引用
        if text.startswith(">"):
            body = text[1:].lstrip()
            out.append("> " + convert_inline(body, name_map, tag_style))
            i += 1
            continue

        # 通常行（インデントは箇条書きネストへ）
        converted = convert_inline(text, name_map, tag_style)
        if depth > 0:
            out.append("  " * (depth - 1) + "- " + converted)
        else:
            out.append(converted)
        i += 1

    return "\n".join(out)
```

- [ ] **Step 4: テストが通ることを確認**

Run: `python -m unittest tests.test_convert.TestConvertLines -v`
Expected: PASS（6 tests OK）

- [ ] **Step 5: コミット**

```bash
git add src/convert.py tests/test_convert.py
git commit -m "feat: 行レベル変換(convert_lines)を追加"
```

---

### Task 7: frontmatterとページ変換（build_frontmatter, convert_page）

**Files:**
- Modify: `src/convert.py`（関数追加）
- Test: `tests/test_convert.py`（テストクラス追加）

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_convert.py` に追加:

```python
class TestPage(unittest.TestCase):
    def test_frontmatter(self):
        from src.convert import build_frontmatter
        page = {"title": "My Page", "created": 1726282522, "updated": 1726282569}
        fm = build_frontmatter(page, "myproj")
        self.assertIn("created: 2024-09-14", fm)
        self.assertIn("updated: 2024-09-14", fm)
        self.assertIn("source: https://scrapbox.io/myproj/My%20Page", fm)
        self.assertTrue(fm.startswith("---\n"))
        self.assertTrue(fm.endswith("\n---"))

    def test_convert_page(self):
        from src.convert import convert_page, build_name_map
        from src.config import Config
        page = {
            "title": "Home",
            "created": 1726282522,
            "updated": 1726282569,
            "lines": ["Home", "see [Other]", "#tag1"],
        }
        nm = build_name_map([page, {"title": "Other"}, {"title": "tag1"}])
        cfg = Config(project="myproj", input="i", vault="v")
        filename, content = convert_page(page, nm, cfg)
        self.assertEqual(filename, "Home.md")
        self.assertIn("# Home", content)        # タイトル見出し
        self.assertIn("[[Other]]", content)     # リンク保持
        self.assertIn("[[tag1]]", content)      # タグ→wikilink
        self.assertNotIn("\nHome\nsee", content)  # 先頭のtitle行は本文から除外
```

- [ ] **Step 2: テストが失敗することを確認**

Run: `python -m unittest tests.test_convert.TestPage -v`
Expected: FAIL（`cannot import name 'build_frontmatter'`）

- [ ] **Step 3: 最小実装を書く**

`src/convert.py` に追加（`from .loader import normalize_lines` を先頭importに追加）:

冒頭のimport群に以下を追記:

```python
from .loader import normalize_lines
```

末尾に関数を追加:

```python
def _fmt_date(unix) -> str:
    if not unix:
        return ""
    return datetime.fromtimestamp(unix, tz=timezone.utc).strftime("%Y-%m-%d")


def build_frontmatter(page: dict, project: str) -> str:
    lines = ["---"]
    created = _fmt_date(page.get("created"))
    updated = _fmt_date(page.get("updated"))
    title = page.get("title", "")
    if created:
        lines.append(f"created: {created}")
    if updated:
        lines.append(f"updated: {updated}")
    if project:
        source = f"https://scrapbox.io/{project}/{urllib.parse.quote(title)}"
        lines.append(f"source: {source}")
    lines.append("---")
    return "\n".join(lines)


def convert_page(page: dict, name_map: dict, config) -> tuple:
    """1ページを (ファイル名, Markdown本文) へ変換する。"""
    title = page.get("title", "")
    lines = normalize_lines(page)
    # 先頭行はタイトルと重複するため本文から除外
    if lines and lines[0] == title:
        lines = lines[1:]
    fm = build_frontmatter(page, config.project)
    body = convert_lines(lines, name_map, config.tag_style)
    filename = name_map.get(title, safe_filename(title)) + ".md"
    content = f"{fm}\n\n# {title}\n\n{body}\n"
    return filename, content
```

- [ ] **Step 4: テストが通ることを確認**

Run: `python -m unittest tests.test_convert.TestPage -v`
Expected: PASS（2 tests OK）

- [ ] **Step 5: 全テストを再確認**

Run: `python -m unittest discover -s tests -v`
Expected: 全テストPASS（config/loader/convert）

- [ ] **Step 6: コミット**

```bash
git add src/convert.py tests/test_convert.py
git commit -m "feat: frontmatterとページ変換(convert_page)を追加"
```

---

### Task 8: CLIエントリポイントと書き出し・検証（cli.py）

**Files:**
- Create: `src/cli.py`
- Test: `tests/test_cli.py`

- [ ] **Step 1: 失敗するテストを書く**

`tests/test_cli.py`:

```python
import json
import os
import tempfile
import unittest

from src.cli import run


class TestCliRun(unittest.TestCase):
    def _export(self, pages):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "export.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"pages": pages}, f)
        return path

    def test_writes_files_and_counts(self):
        export = self._export([
            {"title": "Home", "lines": ["Home", "see [Other]", "#topic"]},
            {"title": "Other", "lines": ["Other"]},
            {"title": "topic", "lines": ["topic"]},
        ])
        vault = tempfile.mkdtemp()
        from src.config import Config
        cfg = Config(project="p", input=export, vault=vault)
        summary = run(cfg)

        self.assertEqual(summary["pages"], 3)
        self.assertEqual(summary["written"], 3)
        self.assertEqual(summary["failed"], 0)
        self.assertEqual(summary["broken_links"], 0)  # 全リンク先が実在
        self.assertTrue(os.path.exists(os.path.join(vault, "Home.md")))
        with open(os.path.join(vault, "Home.md"), encoding="utf-8") as f:
            content = f.read()
        self.assertIn("[[Other]]", content)
        self.assertIn("[[topic]]", content)

    def test_dry_run_writes_nothing(self):
        export = self._export([{"title": "A", "lines": ["A"]}])
        vault = tempfile.mkdtemp()
        from src.config import Config
        cfg = Config(project="p", input=export, vault=vault, dry_run=True)
        summary = run(cfg)
        self.assertEqual(summary["written"], 1)        # 変換は成功
        self.assertFalse(os.path.exists(os.path.join(vault, "A.md")))  # 書き出さない


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: テストが失敗することを確認**

Run: `python -m unittest tests.test_cli -v`
Expected: FAIL（`No module named 'src.cli'`）

- [ ] **Step 3: 最小実装を書く**

`src/cli.py`:

```python
import re
import sys
from pathlib import Path

from .config import load_config
from .loader import load_pages
from .convert import build_name_map, convert_page

_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")


def _count_links(content: str, targets: set):
    total = broken = 0
    for m in _WIKILINK_RE.finditer(content):
        total += 1
        if m.group(1) not in targets:
            broken += 1
    return total, broken


def run(config) -> dict:
    """設定に従い全ページを変換・書き出し、サマリ(dict)を返す。"""
    pages = load_pages(config.input)
    name_map = build_name_map(pages)
    targets = set(name_map.values())
    vault = Path(config.vault)
    if not config.dry_run:
        vault.mkdir(parents=True, exist_ok=True)

    written = 0
    failures = []
    link_total = link_broken = 0
    for page in pages:
        try:
            filename, content = convert_page(page, name_map, config)
            t, b = _count_links(content, targets)
            link_total += t
            link_broken += b
            if not config.dry_run:
                (vault / filename).write_text(content, encoding="utf-8")
            written += 1
        except Exception as e:  # noqa: BLE001 - 失敗を集約し処理継続
            failures.append((page.get("title", "?"), repr(e)))

    return {
        "pages": len(pages),
        "written": written,
        "failed": len(failures),
        "failures": failures,
        "links": link_total,
        "broken_links": link_broken,
    }


def main(argv=None) -> int:
    config = load_config(argv)
    summary = run(config)
    print(f"pages: {summary['pages']}  written: {summary['written']}  "
          f"failed: {summary['failed']}")
    print(f"links: {summary['links']}  broken: {summary['broken_links']}"
          + ("  (dry-run: 書き出しなし)" if config.dry_run else ""))
    for title, err in summary["failures"]:
        print(f"  FAIL {title}: {err}", file=sys.stderr)
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: テストが通ることを確認**

Run: `python -m unittest tests.test_cli -v`
Expected: PASS（2 tests OK）

- [ ] **Step 5: 全テストを再確認**

Run: `python -m unittest discover -s tests -v`
Expected: 全テストPASS

- [ ] **Step 6: コミット**

```bash
git add src/cli.py tests/test_cli.py
git commit -m "feat: CLIエントリポイントと書き出し・リンク検証(cli.py)を追加"
```

---

### Task 9: 仕上げ（READMEのテストコマンド整合・全体確認）

**Files:**
- Modify: `README.md`

- [ ] **Step 1: READMEのテストコマンドを unittest に修正**

`README.md` の「テスト」節を以下に置換:

```markdown
## テスト

```bash
python -m unittest discover -s tests -v
```
```

- [ ] **Step 2: 全テストが通ることを最終確認**

Run: `python -m unittest discover -s tests -v`
Expected: 全テストPASS（config 3 + loader 4 + convert 多数 + cli 2）

- [ ] **Step 3: 個人情報がGit管理対象に漏れていないか確認**

Run: `git add -A && git grep -n -iE "Mobile Documents|iCloud~md~obsidian|takumines1@gmail" -- . ':!data'`
Expected: 出力なし（漏れなし）

- [ ] **Step 4: コミット**

```bash
git add README.md
git commit -m "docs: READMEのテストコマンドをunittestに統一"
```

---

## 実行後の手動移行手順（本番）

実装完了後、利用者（あなた）が実データを移行する手順:

1. ブラウザでScrapboxにGoogleログイン → `https://scrapbox.io/api/page-data/export/takumines.json` を取得し `data/takumines.json` に保存。
2. `cp config.example.json config.json` し、`project`=`takumines`、`vault`=Obsidian vaultの絶対パスを設定。
3. `python -m src.cli --dry-run` で `pages: 413` とリンク統計を確認。
4. 問題なければ `python -m src.cli` で本実行。
5. Obsidianでグラフビュー／代表ページのバックリンクを目視確認。

> 注: `data/takumines.json` と `config.json` は `.gitignore` 済みでコミットされない。

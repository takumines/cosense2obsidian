import re
import urllib.parse
from datetime import datetime, timezone

from .loader import normalize_lines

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


def parse_indent(line: str):
    """先頭インデント(全角スペース/タブ/半角スペース)を段数に変換。

    戻り値: (深さ, インデント除去後テキスト)
    """
    i = 0
    while i < len(line) and line[i] in ("　", "\t", " "):
        i += 1
    return i, line[i:]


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
    # アイコン参照は除去（[/icons/x.icon] / [/project/x.icon] / [名前.icon] すべて）
    if inner.endswith(".icon"):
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
            # Markdownのテーブルは前後に空行が必要（箇条書き等と隣接すると非認識）
            if out and out[-1] != "":
                out.append("")
            out.extend(_render_table(rows))
            if i < n and lines[i].strip() != "":
                out.append("")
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

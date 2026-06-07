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

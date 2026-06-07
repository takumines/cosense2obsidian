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

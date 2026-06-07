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

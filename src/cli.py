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

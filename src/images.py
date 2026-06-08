"""画像のローカル化。

vault 内の `![](url)` 画像埋め込みを走査し、画像をダウンロードして
vault/attachments/ に保存、リンクを Obsidian の `![[ファイル名]]` 形式へ書き換える。

scrapbox.io/files の画像は有効期限付きの署名URLへリダイレクトされ、Obsidian
から直接表示できないため、ローカル保存して永続化する。
"""
import argparse
import hashlib
import re
import sys
import urllib.request
from pathlib import Path

_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
_IMG_MD_RE = re.compile(r"!\[\]\((https?://[^\s)]+)\)")
_EXT_RE = re.compile(r"\.(png|jpe?g|gif|webp|svg)(?:[?#]|$)", re.IGNORECASE)


def image_urls(content: str) -> list:
    """Markdown画像埋め込み `![](url)` の URL を抽出する（通常リンクは対象外）。"""
    return _IMG_MD_RE.findall(content)


def local_filename(url: str) -> str:
    """URLから安定・衝突しないローカルファイル名を作る。"""
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    m = _EXT_RE.search(url)
    ext = m.group(1).lower() if m else "png"
    if ext == "jpeg":
        ext = "jpg"
    return f"{digest}.{ext}"


def rewrite_embeds(content: str, url_to_name: dict) -> str:
    """`![](url)` を `![[ローカル名]]` へ書き換える（未知URLはそのまま）。"""
    def repl(m):
        name = url_to_name.get(m.group(1))
        return f"![[{name}]]" if name else m.group(0)
    return _IMG_MD_RE.sub(repl, content)


def download(url: str, dest: Path) -> None:
    """画像をダウンロードして dest に保存（ブラウザUA・リダイレクト追従）。"""
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    dest.write_bytes(data)


def localize(vault_path: str, scrapbox_only: bool = False) -> dict:
    """vault内の画像をローカル化し、サマリ(dict)を返す。"""
    vault = Path(vault_path)
    attachments = vault / "attachments"
    attachments.mkdir(exist_ok=True)

    # 1. 全mdから画像URLを収集
    md_files = sorted(p for p in vault.glob("*.md"))
    url_to_name = {}
    for md in md_files:
        for url in image_urls(md.read_text(encoding="utf-8")):
            if scrapbox_only and "scrapbox.io/files" not in url:
                continue
            url_to_name.setdefault(url, local_filename(url))

    # 2. ダウンロード（既存はスキップ＝冪等）
    downloaded = skipped = 0
    failures = []
    for url, name in url_to_name.items():
        dest = attachments / name
        if dest.exists():
            skipped += 1
            continue
        try:
            download(url, dest)
            downloaded += 1
        except Exception as e:  # noqa: BLE001 - 失敗を集約し処理継続
            failures.append((url, repr(e)))

    # 3. ダウンロード成功したURLのみリンク書き換え
    ok_urls = {u: n for u, n in url_to_name.items()
               if (attachments / n).exists()}
    rewritten = 0
    for md in md_files:
        content = md.read_text(encoding="utf-8")
        new = rewrite_embeds(content, ok_urls)
        if new != content:
            md.write_text(new, encoding="utf-8")
            rewritten += 1

    return {
        "images": len(url_to_name),
        "downloaded": downloaded,
        "skipped": skipped,
        "failed": len(failures),
        "failures": failures,
        "files_rewritten": rewritten,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="vault内の画像をローカル化する")
    parser.add_argument("--vault", required=True)
    parser.add_argument("--scrapbox-only", action="store_true",
                        help="scrapbox.io/files の画像のみ対象にする")
    args = parser.parse_args(argv)

    summary = localize(args.vault, scrapbox_only=args.scrapbox_only)
    print(f"images: {summary['images']}  downloaded: {summary['downloaded']}  "
          f"skipped: {summary['skipped']}  failed: {summary['failed']}")
    print(f"files rewritten: {summary['files_rewritten']}")
    for url, err in summary["failures"]:
        print(f"  FAIL {url}: {err}", file=sys.stderr)
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

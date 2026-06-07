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

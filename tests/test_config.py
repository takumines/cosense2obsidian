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

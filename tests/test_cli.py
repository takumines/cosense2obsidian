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

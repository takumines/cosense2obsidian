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

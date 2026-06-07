import unittest

from src.convert import safe_filename, build_name_map


class TestSafeFilename(unittest.TestCase):
    def test_replaces_slash_with_fullwidth(self):
        self.assertEqual(safe_filename("a/b"), "a／b")

    def test_replaces_other_invalid_chars(self):
        self.assertEqual(safe_filename('a:b*c?d"e<f>g|h\\i'),
                         "a：b＊c？d＂e＜f＞g｜h＼i")

    def test_empty_becomes_untitled(self):
        self.assertEqual(safe_filename("   "), "untitled")


class TestBuildNameMap(unittest.TestCase):
    def test_maps_every_title(self):
        pages = [{"title": "Foo"}, {"title": "Bar/Baz"}]
        nm = build_name_map(pages)
        self.assertEqual(nm["Foo"], "Foo")
        self.assertEqual(nm["Bar/Baz"], "Bar／Baz")

    def test_resolves_collisions(self):
        # 安全化後に衝突する2タイトル（大文字小文字違い）
        pages = [{"title": "API"}, {"title": "api"}]
        nm = build_name_map(pages)
        self.assertNotEqual(nm["API"], nm["api"])  # 別ファイル名になる


class TestParseIndent(unittest.TestCase):
    def test_no_indent(self):
        from src.convert import parse_indent
        self.assertEqual(parse_indent("hello"), (0, "hello"))

    def test_halfwidth_space(self):
        from src.convert import parse_indent
        self.assertEqual(parse_indent(" hello"), (1, "hello"))

    def test_fullwidth_then_tab(self):
        from src.convert import parse_indent
        # 全角スペース + タブ = 深さ2
        self.assertEqual(parse_indent("　\thello"), (2, "hello"))


if __name__ == "__main__":
    unittest.main()

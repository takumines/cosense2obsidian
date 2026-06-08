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


class TestConvertInline(unittest.TestCase):
    def _c(self, text, name_map=None, tag_style="wikilink"):
        from src.convert import convert_inline
        return convert_inline(text, name_map or {}, tag_style)

    def test_internal_link(self):
        self.assertEqual(self._c("see [Page Name] here"),
                         "see [[Page Name]] here")

    def test_internal_link_uses_name_map(self):
        self.assertEqual(self._c("[a/b]", {"a/b": "a／b"}), "[[a／b]]")

    def test_internal_link_strips_line_anchor(self):
        self.assertEqual(self._c("[Page#671b0a]"), "[[Page]]")

    def test_hashtag_to_wikilink(self):
        self.assertEqual(self._c("foo #DDD bar"), "foo [[DDD]] bar")

    def test_hashtag_style_hashtag(self):
        self.assertEqual(self._c("#DDD", tag_style="hashtag"), "#DDD")

    def test_hashtag_style_both(self):
        self.assertEqual(self._c("#DDD", tag_style="both"), "#DDD [[DDD]]")

    def test_url_fragment_not_treated_as_tag(self):
        # URL中の #fragment はタグにしない（前が空白でない）
        self.assertEqual(self._c("https://x.com/a#b"), "https://x.com/a#b")

    def test_bold(self):
        self.assertEqual(self._c("[* strong]"), "**strong**")

    def test_italic(self):
        self.assertEqual(self._c("[/ em]"), "*em*")

    def test_strike(self):
        self.assertEqual(self._c("[- del]"), "~~del~~")

    def test_highlight(self):
        self.assertEqual(self._c("[! hi]"), "==hi==")

    def test_external_link_label_first(self):
        self.assertEqual(self._c("[jwt.io https://jwt.io/]"),
                         "[jwt.io](https://jwt.io/)")

    def test_external_link_url_first(self):
        self.assertEqual(self._c("[https://jwt.io/ jwt.io]"),
                         "[jwt.io](https://jwt.io/)")

    def test_image(self):
        self.assertEqual(self._c("[https://example.com/x.png]"),
                         "![](https://example.com/x.png)")

    def test_icon_removed(self):
        self.assertEqual(self._c("[/icons/GitHub_2.icon] hi"), " hi")

    def test_icon_without_slash_removed(self):
        # スラッシュなしのアイコン記法（[名前.icon]）も除去する
        self.assertEqual(self._c("[hr.icon]"), "")
        self.assertEqual(self._c("[takumines.icon] hi"), " hi")

    def test_formula(self):
        self.assertEqual(self._c("[$ x^2]"), "$x^2$")


class TestConvertLines(unittest.TestCase):
    def _c(self, lines, name_map=None, tag_style="wikilink"):
        from src.convert import convert_lines
        return convert_lines(lines, name_map or {}, tag_style)

    def test_heading_levels(self):
        out = self._c(["[*** Big]", "[** Mid]", "[* Bold]"])
        self.assertEqual(out, "## Big\n### Mid\n**Bold**")

    def test_quote(self):
        self.assertEqual(self._c(["> hi [Page]"]), "> hi [[Page]]")

    def test_nested_bullets(self):
        out = self._c([" a", "　\tb"])
        self.assertEqual(out, "- a\n  - b")

    def test_blank_line(self):
        self.assertEqual(self._c(["a", "", "b"]), "a\n\nb")

    def test_code_block(self):
        lines = ["code:python", " print(1)", " x = 2", "after"]
        out = self._c(lines)
        self.assertEqual(out, "```python\nprint(1)\nx = 2\n```\nafter")

    def test_table(self):
        lines = ["table:t", " h1\th2", " a\tb"]
        out = self._c(lines)
        self.assertEqual(
            out,
            "| h1 | h2 |\n| --- | --- |\n| a | b |",
        )

    def test_table_separated_by_blank_lines(self):
        # テーブルは前後に空行を入れないとMarkdownとして認識されない
        lines = ["- intro", "table:t", " h1\th2", " a\tb", "outro"]
        out = self._c(lines)
        self.assertEqual(
            out,
            "- intro\n\n| h1 | h2 |\n| --- | --- |\n| a | b |\n\noutro",
        )


class TestPage(unittest.TestCase):
    def test_frontmatter(self):
        from src.convert import build_frontmatter
        page = {"title": "My Page", "created": 1726282522, "updated": 1726282569}
        fm = build_frontmatter(page, "myproj")
        self.assertIn("created: 2024-09-14", fm)
        self.assertIn("updated: 2024-09-14", fm)
        self.assertIn("source: https://scrapbox.io/myproj/My%20Page", fm)
        self.assertTrue(fm.startswith("---\n"))
        self.assertTrue(fm.endswith("\n---"))

    def test_convert_page(self):
        from src.convert import convert_page, build_name_map
        from src.config import Config
        page = {
            "title": "Home",
            "created": 1726282522,
            "updated": 1726282569,
            "lines": ["Home", "see [Other]", "#tag1"],
        }
        nm = build_name_map([page, {"title": "Other"}, {"title": "tag1"}])
        cfg = Config(project="myproj", input="i", vault="v")
        filename, content = convert_page(page, nm, cfg)
        self.assertEqual(filename, "Home.md")
        self.assertIn("# Home", content)        # タイトル見出し
        self.assertIn("[[Other]]", content)     # リンク保持
        self.assertIn("[[tag1]]", content)      # タグ→wikilink
        self.assertNotIn("\nHome\nsee", content)  # 先頭のtitle行は本文から除外


if __name__ == "__main__":
    unittest.main()

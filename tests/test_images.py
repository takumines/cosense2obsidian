import unittest

from src.images import image_urls, local_filename, rewrite_embeds


class TestImageUrls(unittest.TestCase):
    def test_extracts_markdown_image_urls(self):
        content = "a ![](https://x.com/a.png) b ![](https://y.com/b.jpg)"
        self.assertEqual(
            image_urls(content),
            ["https://x.com/a.png", "https://y.com/b.jpg"],
        )

    def test_ignores_normal_links(self):
        # [label](url) は画像埋め込みではないので対象外
        self.assertEqual(image_urls("[jwt.io](https://jwt.io/)"), [])


class TestLocalFilename(unittest.TestCase):
    def test_stable_and_keeps_extension(self):
        url = "https://scrapbox.io/files/66ceb9fe.png"
        name = local_filename(url)
        self.assertTrue(name.endswith(".png"))
        self.assertEqual(name, local_filename(url))  # 冪等

    def test_distinct_urls_distinct_names(self):
        self.assertNotEqual(
            local_filename("https://x.com/L.png"),
            local_filename("https://y.com/L.png"),
        )

    def test_jpeg_normalized_to_jpg(self):
        self.assertTrue(local_filename("https://x.com/a.jpeg").endswith(".jpg"))

    def test_unknown_extension_defaults_png(self):
        self.assertTrue(local_filename("https://gyazo.com/abc123").endswith(".png"))


class TestRewriteEmbeds(unittest.TestCase):
    def test_rewrites_known_url_to_wikilink_embed(self):
        content = "![](https://x.com/a.png)"
        out = rewrite_embeds(content, {"https://x.com/a.png": "deadbeef.png"})
        self.assertEqual(out, "![[deadbeef.png]]")

    def test_leaves_unknown_url_untouched(self):
        content = "![](https://x.com/a.png)"
        self.assertEqual(rewrite_embeds(content, {}), content)


if __name__ == "__main__":
    unittest.main()

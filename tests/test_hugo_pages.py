import json
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://codertectura.github.io/"
PREFIX = "/"
OLD_PROJECT_PATH = "CODERTECTURA-Blog"
HUGO = shutil.which("hugo") or str(ROOT / ".tools" / "hugo" / "hugo.exe")


class ArticleImageTests(unittest.TestCase):
    def test_article_image_folders_match_dated_posts(self):
        posts = {post.stem for post in (ROOT / "content" / "posts").glob("*.md")}
        for folder in (ROOT / "static" / "images").iterdir():
            if folder.is_dir() and folder.name != "readme":
                with self.subTest(folder=folder.name):
                    self.assertRegex(folder.name, r"^\d{4}-\d{2}-\d{2}-.+")
                    self.assertIn(folder.name, posts, "no Markdown file matches this image folder")

    def test_local_article_assets_match_markdown_filename(self):
        static = ROOT / "static"
        assets = {path.relative_to(static).as_posix() for path in (static / "images").rglob("*") if path.is_file()}
        for post in (ROOT / "content" / "posts").glob("*.md"):
            text = post.read_text(encoding="utf-8")
            for url in re.findall(r'''(?:^|[\s"'(=,])/(images/[^/\s"'<>]+/[^\s"'<>),|?#]+)''', text, re.MULTILINE):
                with self.subTest(post=post.name, image=url):
                    self.assertEqual(url.split("/")[1], post.stem)
                    self.assertIn(unquote(url), assets)


class UrlCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
        self.canonicals = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        for name in ("href", "src", "poster", "data-index-url"):
            value = attributes.get(name)
            if value:
                self.urls.append(value)
        if tag == "link" and attributes.get("rel") == "canonical":
            self.canonicals.append(attributes.get("href"))
        self.urls.extend(re.findall(r"url\(\s*['\"]?([^)'\"]+)", attributes.get("style", "")))


@unittest.skipUnless(Path(HUGO).is_file(), "Hugo executable not available")
class GitHubPagesBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        temporary = Path(cls.temp.name)
        content = temporary / "content"
        shutil.copytree(ROOT / "content", content)
        (content / "posts" / "pages-migration-check.md").write_text(
            '---\ntitle: "Pages migration check"\ndate: 2020-01-01\n'
            'slug: "pages-migration-check"\naliases: ["/old-pages-migration-check/"]\n---\n\n'
            '[Root link](/posts/aop-parte-1/?view=full#details)\n\n'
            '[Old domain](https://www.codertectura.com/posts/aop-parte-1/?view=full#details)\n\n'
            '[Old protocol-relative domain](//codertectura.com/posts/aop-parte-1/)\n\n'
            '[Old domain root](https://codertectura.com?view=full#details)\n\n'
            '[External link](https://example.com/path)\n\n'
            '[External host](//example.com/path)\n\n'
            '[Anchor](#details)\n\n'
            '{{< notice >}}\n[Notice link](/posts/aop-parte-1/)\n{{< /notice >}}\n',
            encoding="utf-8",
        )
        cls.site = temporary / "site"
        cls.local = temporary / "local"
        for destination, base_url in ((cls.site, None), (cls.local, "http://localhost:1313/")):
            command = [HUGO, "--gc", "--minify", "--contentDir", str(content), "--destination", str(destination)]
            if base_url:
                command.extend(("--baseURL", base_url))
            subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)

    def parse(self, path):
        parser = UrlCollector()
        parser.feed(path.read_text(encoding="utf-8"))
        return parser

    def test_rendered_urls_and_assets_use_project_prefix(self):
        pages = list(self.site.rglob("*.html"))
        self.assertGreater(len(pages), 100)
        for page in pages:
            parsed = self.parse(page)
            for url in parsed.urls:
                if url.startswith("/") and not url.startswith("//"):
                    self.assertTrue(url.startswith(PREFIX), f"{page}: {url}")
                    self.assertFalse(url.startswith("/" + OLD_PROJECT_PATH), f"{page}: {url}")
                self.assertNotIn("rliberoff.github.io", url, f"{page}: {url}")
            for canonical in parsed.canonicals:
                self.assertTrue(canonical.startswith(BASE_URL), f"{page}: {canonical}")
        home = self.parse(self.site / "index.html")
        self.assertEqual(home.canonicals, [BASE_URL])
        self.assertIn(PREFIX + "images/logo.png", home.urls)
        self.assertTrue((self.site / "images" / "logo.png").is_file())
        self.assertTrue((self.site / ".nojekyll").is_file())
        css_url = next(url for url in home.urls if "/css/main." in url)
        css = self.site / unquote(urlsplit(css_url).path.removeprefix(PREFIX))
        self.assertIn("../images/not-found.gif", css.read_text(encoding="utf-8"))
        self.assertTrue((self.site / "images" / "not-found.gif").is_file())
        self.assertIn(PREFIX + "search-index.json", self.parse(self.site / "search" / "index.html").urls)
        video = self.parse(self.site / "posts" / "propulsion-lab-4-dublin" / "index.html")
        video_path = "images/2022-11-17-propulsion-lab-4-dublin/bracito.mp4"
        self.assertIn(PREFIX + video_path, video.urls)
        self.assertTrue((self.site / video_path).is_file())

    def test_legacy_links_aliases_search_and_feeds(self):
        article = self.parse(self.site / "posts" / "pages-migration-check" / "index.html")
        self.assertEqual(article.urls.count(PREFIX + "posts/aop-parte-1/?view=full#details"), 2)
        self.assertIn(PREFIX + "posts/aop-parte-1/", article.urls)
        self.assertIn(PREFIX + "?view=full#details", article.urls)
        self.assertTrue((self.site / "posts" / "aop-parte-1" / "index.html").is_file())
        self.assertIn("https://example.com/path", article.urls)
        self.assertIn("//example.com/path", article.urls)
        self.assertIn("#details", article.urls)
        self.assertNotIn("https://www.codertectura.com/posts/aop-parte-1/?view=full#details", article.urls)
        alias = (self.site / "old-pages-migration-check" / "index.html").read_text(encoding="utf-8")
        self.assertIn(BASE_URL + "posts/pages-migration-check/", alias)
        index = json.loads((self.site / "search-index.json").read_text(encoding="utf-8"))
        self.assertTrue(index)
        for item in index:
            self.assertTrue(item["permalink"].startswith(PREFIX))
            self.assertTrue((self.site / unquote(item["permalink"].removeprefix(PREFIX)) / "index.html").is_file())
        for filename in ("index.xml", "sitemap.xml"):
            content = (self.site / filename).read_text(encoding="utf-8")
            ET.fromstring(content)
            self.assertIn(BASE_URL, content)
            self.assertNotIn("codertectura.com", content)
            self.assertNotIn("rliberoff.github.io", content)

    def test_local_root_build_remains_usable(self):
        home = self.parse(self.local / "index.html")
        self.assertEqual(home.canonicals, ["http://localhost:1313/"])
        self.assertIn("/images/logo.png", home.urls)
        article = self.parse(self.local / "posts" / "pages-migration-check" / "index.html")
        self.assertIn("/posts/aop-parte-1/?view=full#details", article.urls)
        self.assertIn("/posts/aop-parte-1/", article.urls)


if __name__ == "__main__":
    unittest.main()
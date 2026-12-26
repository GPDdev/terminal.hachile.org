import unittest
from unittest.mock import patch

from scripts.index_sites import candidate, html_doc, registry
from scripts.visibility import clean_doc


class PublicIndexTests(unittest.TestCase):
    def test_public_cv_omits_student_numbers(self):
        for field in ("学号\n1234567", "Student ID\n1234567", "学号：1234567", "Student ID: 1234567"):
            doc = {"url": "https://cv.hachile.org/", "path": "index.txt",
                   "title": "CV", "text": f"Profile\n{field}\nSchool", "links": []}
            clean = clean_doc("cv", doc)
            self.assertEqual(clean["text"], "Profile\nSchool")
            self.assertEqual(clean_doc("cv", clean), clean)
            self.assertEqual(clean_doc("tj", doc)["text"], doc["text"])

    def test_folded_directory_never_restores_old_mounts(self):
        cards = "".join(f'<a class="site-link" href="https://{key}.hachile.org/">'
                        f'<span class="site-name">{key}</span><span class="site-description">Info</span></a>'
                        for key in ("blog", "home", "cloudsdale"))
        page = f'<div id="directory">{cards}<div hidden data-cloudsdale>' \
               '<a class="site-link" href="https://sky.hachile.org/"><span class="site-name">Sky</span></a></div></div>'
        with patch("scripts.index_sites.get", return_value=("", None, page)):
            ids = {site["id"] for site in registry([])}
        self.assertTrue({"blog", "home"} <= ids)
        self.assertFalse(ids & {"sky", "cloudsdale"})

    def test_personal_links_and_social_cards(self):
        html = """<a href="https://sky.hachile.org/">Old identity</a>
            <a href="https://gallery.hachile.org/">Art</a>
            <button data-copy="PegasusBluie">Music</button>
            <a href="https://x.com/GPDdev">Developer</a>"""
        doc, found = html_doc("https://2.hachile.org/en/", html)
        self.assertEqual(doc["text"], "Developer")
        self.assertEqual(found, ["https://x.com/GPDdev"])
        self.assertEqual(html_doc("https://old.hachile.org/skyblue/", html), (None, []))
        self.assertEqual(html_doc("https://cloudsdale.hachile.org/groups/", html), (None, []))
        doc, found = html_doc("https://site.hachile.org/", """<p>Directory</p>
            <a href="https://cloudsdale.hachile.org/sites/">Folded sites</a>
            <div hidden data-cloudsdale><span>Archived titles</span></div>""")
        self.assertEqual((doc["text"], found), ("Directory", []))

    def test_restored_index_and_dev_exception(self):
        doc = dict(title="Projects", url="https://dev.hachile.org/", path="index.txt",
                   text="Brony Map\nSkyblue\nOther project",
                   links=[["Map", "https://bronymap.hachile.org/"], ["Art", "https://gallery.hachile.org/"]])
        self.assertEqual(clean_doc("home", doc)["text"], "Other project")
        self.assertEqual(clean_doc("home", doc)["links"], [])
        self.assertEqual(clean_doc("dev", doc)["text"], "Brony Map\nOther project")
        self.assertEqual(clean_doc("dev", doc)["links"], doc["links"][:1])
        doc["text"] = "03 / CLUBS\n04 / MLP\nGroup 123456\n05 / NEWLY ADDED\nNew club"
        self.assertNotIn("123456", clean_doc("groups", doc)["text"])
        self.assertIn("New club", clean_doc("groups", doc)["text"])
        doc["text"] = "MLP is a multilayer perceptron."
        self.assertEqual(clean_doc("blog", doc)["text"], doc["text"])

    def test_published_article_metadata_math_code_and_original_media(self):
        html = """<html><head><title>算法笔记</title>
        <meta property="article:published_time" content="2026-11-01">
        <meta property="article:tag" content="算法"></head><body>
        <nav><a href="/">首页</a></nav><article class="prose"><p>推导</p>
        <span class="katex"><math><semantics><annotation encoding="application/x-tex">x^2</annotation></semantics></math></span>
        <pre><code>if active:
    print(1)

finish()</code></pre><img src="/plot.png" alt="结果图"></article></body></html>"""
        doc, _ = html_doc("https://blog.hachile.org/posts/example/", html)
        self.assertIn("发布日期  2026-11-01", doc["text"])
        self.assertIn("标签  算法", doc["text"])
        self.assertIn("x^2", doc["text"])
        self.assertIn("if active:\n    print(1)\n\nfinish()", doc["text"])
        self.assertEqual(doc["links"][0], ["结果图", "https://blog.hachile.org/plot.png"])
        self.assertNotIn("首页", doc["text"])

    def test_index_scope_and_equivalent_site_urls(self):
        root = "https://old.hachile.org/"
        self.assertEqual(candidate(root, "http://old.hachile.org/gunpowder/#about"), root + "gunpowder/")
        self.assertIsNone(candidate(root, "http://old.hachile.org/skyblue/#about"))
        self.assertIsNone(candidate("https://bronymap.hachile.org/", "https://bronymap.hachile.org/"))
        for address in ["https://example.com/", root + "auth/callback", root + "p?token=123", root + "a.jpg"]:
            self.assertIsNone(candidate(root, address))
        doc, links = html_doc(root, '<meta name="robots" content="noindex"><p>excluded</p>')
        self.assertIsNone(doc)
        self.assertEqual(links, [])

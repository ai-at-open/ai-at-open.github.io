"""Regression cases from the ai.at.open release posts."""
import json
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree

from scripts import build


class InlineTests(unittest.TestCase):
    def test_asterisks_in_code_do_not_steal_strong_delimiters(self):
        for fragment in ("raw/sources/*.md", "wiki/*.md", "Threshold N* = 2x", "**", "a ** b"):
            with self.subTest(fragment=fragment):
                self.assertEqual(
                    build.inline_md(f"**결과(`{fragment}`)**는 **0개**입니다."),
                    f"<strong>결과(<code>{fragment}</code>)</strong>는 <strong>0개</strong>입니다.",
                )

    def test_asterisk_variable_inside_nested_bold_list_item(self):
        source = "- **`N = 3x` (기준점 `N* = 2x` 비교)**: **365일 실험**"
        self.assertIn(
            "<li><strong><code>N = 3x</code> (기준점 <code>N* = 2x</code> 비교)</strong>"
            ": <strong>365일 실험</strong></li>",
            build.render_markdown(source),
        )

    def test_protected_code_and_escapes(self):
        self.assertEqual(build.inline_md("`[링크](https://example.org) **x** <&>`"),
                         "<code>[링크](https://example.org) **x** &lt;&amp;&gt;</code>")
        self.assertEqual(build.inline_md("``한 ` 글자``"), "<code>한 ` 글자</code>")
        self.assertEqual(build.inline_md(r"\*\* & <b>"), "** &amp; &lt;b&gt;")
        self.assertEqual(build.inline_md("2 * 3, N*"), "2 * 3, N*")

    def test_links_and_formatting_in_both_directions(self):
        self.assertEqual(
            build.inline_md("**[Memorise](https://example.org/a(b)?v=1&x=2)**를"),
            '<strong><a href="https://example.org/a(b)?v=1&amp;x=2" rel="noopener noreferrer">'
            "Memorise</a></strong>를",
        )
        self.assertEqual(build.inline_md("[**결과** `N*`](/assets/a.json)"),
                         '<a href="/assets/a.json"><strong>결과</strong> <code>N*</code></a>')

    def test_bad_inline_markdown_is_rejected(self):
        for source in (
            "**미완성", "끝**", "앞 ** 뒤 **", "**강조 **", "****", "`열기", "[표](/missing",
            "[깨짐](javascript:alert(1))", '[문서](https://example.org/"onclick="oops)',
            "[**여기](https://example.org)**",
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                build.inline_md(source)


class BlockTests(unittest.TestCase):
    def test_code_fence_is_opaque(self):
        self.assertEqual(
            build.render_markdown("```bash\necho ** ` | {{X}} <&\n```"),
            '<pre><code class="language-bash">echo ** ` | {{X}} &lt;&amp;</code></pre>',
        )

    def test_tables_use_scoped_headers_and_inline_parser(self):
        result = build.render_markdown("| 유형 | 값 |\n| --- | --- |\n| **위키** | `*.md` |")
        self.assertIn('<th scope="col">유형</th>', result)
        self.assertIn('<th scope="row"><strong>위키</strong></th>', result)
        self.assertIn('<td><code>*.md</code></td>', result)

    def test_bad_blocks_fail_with_line_numbers(self):
        for source, line in (
            ("문단\n\n```bash\n**literal", 3), ("문단\n\n{{UNKNOWN}}", 3),
            ("문단\n\n- 항목\n- **깨진 강조", 4), ("## 제목\n\n`코드", 3),
            ("| A | B |\n| --- | --- |\n| 값 |", 3),
            ("| A | B |\n| --- |", 2), ("문장\n**강조", 2),
        ):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, f"line {line}:"):
                build.render_markdown(source)

    def test_known_shortcodes(self):
        self.assertIn("<svg ", build.render_markdown("{{ARCHITECTURE_DIAGRAM}}"))
        self.assertIn("<table ", build.render_markdown("{{COMPARISON_TABLE}}"))
        self.assertIn("memorise-benchmark.svg", build.render_markdown("{{MEMORISE_BENCHMARK_CHART}}"))


class Prose(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.depth = self.code = 0

    def handle_starttag(self, tag, attrs):
        if tag == "div" and (self.depth or dict(attrs).get("class") == "prose"):
            self.depth += 1
        if tag == "code":
            self.code += 1

    def handle_endtag(self, tag):
        if tag == "div" and self.depth:
            self.depth -= 1
        if tag == "code":
            self.code -= 1

    def handle_data(self, data):
        if self.depth and not self.code:
            self.text.append(data)


class PublishedFilesTests(unittest.TestCase):
    def test_generated_articles_match_markdown(self):
        home_html = (build.ROOT / "index.html").read_text(encoding="utf-8")
        feed_xml = (build.ROOT / "feed.xml").read_text(encoding="utf-8")
        sitemap_xml = (build.ROOT / "sitemap.xml").read_text(encoding="utf-8")
        llms_txt = (build.ROOT / "llms.txt").read_text(encoding="utf-8")
        for file in (build.ROOT / "content/posts").glob("*.md"):
            meta, body = build.parse_frontmatter(file.read_text(encoding="utf-8"))
            rendered = build.render_markdown(body)
            self.assertTrue(rendered.strip())
            with self.subTest(post=meta["slug"]):
                page = build.ROOT / "posts" / meta["slug"] / "index.html"
                slug_url = f"/posts/{meta['slug']}/"
                if build.is_draft(meta):
                    self.assertFalse(page.exists())
                    for surface in (home_html, feed_xml, sitemap_xml, llms_txt):
                        self.assertNotIn(slug_url, surface)
                    continue
                html = page.read_text(encoding="utf-8")
                self.assertIn(rendered, html)
                prose = Prose()
                prose.feed(html)
                text = "".join(prose.text)
                self.assertTrue(text.strip())
                self.assertNotRegex(text, r"\*\*|`|\{\{[A-Z_]+\}\}|\]\(https?://")
                schema = json.loads(html.split('type="application/ld+json">', 1)[1].split("</script>", 1)[0])
                self.assertEqual(schema["headline"], meta["title"])
                self.assertEqual(schema["datePublished"], meta["date"])

    def test_draft_posts_are_validated_but_excluded_from_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            posts_dir = Path(tmp)
            (posts_dir / "2026-12-19-published.md").write_text(
                '---\ntitle: "공개 글"\nslug: "published-post"\ndate: "2026-12-19"\n'
                'description: "공개 요약"\n---\n\n공개 본문입니다.\n',
                encoding="utf-8",
            )
            (posts_dir / "2026-12-19-draft.md").write_text(
                '---\ntitle: "비공개 초안"\nslug: "draft-post"\ndate: "2026-12-19"\n'
                'draft: true\ndescription: "초안 요약"\n---\n\n초안 본문입니다.\n',
                encoding="utf-8",
            )
            pages = build.render_site(posts_dir)
            self.assertIn(build.ROOT / "posts" / "published-post" / "index.html", pages)
            self.assertNotIn(build.ROOT / "posts" / "draft-post" / "index.html", pages)
            for key in ("index.html", "feed.xml", "sitemap.xml", "llms.txt"):
                self.assertIn("/posts/published-post/", pages[build.ROOT / key])
                self.assertNotIn("/posts/draft-post/", pages[build.ROOT / key])

            (posts_dir / "2026-12-19-bad-draft.md").write_text(
                '---\ntitle: "오류"\nslug: "bad-draft"\ndate: "2026-12-19"\n'
                'draft: maybe\ndescription: "요약"\n---\n\n본문\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "draft must be true or false"):
                build.render_site(posts_dir)

    def test_xml(self):
        for name in ("feed.xml", "sitemap.xml"):
            ElementTree.parse(build.ROOT / name)


if __name__ == "__main__":
    unittest.main()

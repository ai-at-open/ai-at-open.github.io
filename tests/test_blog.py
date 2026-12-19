"""Regression cases from the ai.at.open release posts."""
import json
from html.parser import HTMLParser
from pathlib import Path
import unittest
from xml.etree import ElementTree

from scripts import build


class InlineTests(unittest.TestCase):
    def test_asterisks_in_code_do_not_steal_strong_delimiters(self):
        for fragment in ("raw/sources/*.md", "wiki/*.md", "Break-Even N* = 2.19x", "**", "a ** b"):
            with self.subTest(fragment=fragment):
                self.assertEqual(
                    build.inline_md(f"**결과(`{fragment}`)**는 **0개**입니다."),
                    f"<strong>결과(<code>{fragment}</code>)</strong>는 <strong>0개</strong>입니다.",
                )

    def test_original_break_even_item(self):
        source = "- **`N = 3x` (손익분기 `N* = 2.19x` 돌파)**: **39,694 토큰**"
        self.assertIn(
            "<li><strong><code>N = 3x</code> (손익분기 <code>N* = 2.19x</code> 돌파)</strong>"
            ": <strong>39,694 토큰</strong></li>",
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
        for file in (build.ROOT / "content/posts").glob("*.md"):
            meta, body = build.parse_frontmatter(file.read_text(encoding="utf-8"))
            with self.subTest(post=meta["slug"]):
                page = build.ROOT / "posts" / meta["slug"] / "index.html"
                html = page.read_text(encoding="utf-8")
                self.assertIn(build.render_markdown(body), html)
                prose = Prose()
                prose.feed(html)
                text = "".join(prose.text)
                self.assertTrue(text.strip())
                self.assertNotRegex(text, r"\*\*|`|\{\{[A-Z_]+\}\}|\]\(https?://")
                schema = json.loads(html.split('type="application/ld+json">', 1)[1].split("</script>", 1)[0])
                self.assertEqual(schema["headline"], meta["title"])
                self.assertEqual(schema["datePublished"], meta["date"])

    def test_xml(self):
        for name in ("feed.xml", "sitemap.xml"):
            ElementTree.parse(build.ROOT / name)


if __name__ == "__main__":
    unittest.main()

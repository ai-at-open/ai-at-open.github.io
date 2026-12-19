#!/usr/bin/env python3
"""Zero-dependency static blog builder for ai-at-open.github.io."""

from __future__ import annotations

import argparse
import html
import json
import re
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://ai-at-open.github.io"
SITE_NAME = "ai.at.open"
SITE_TITLE = "ai.at.open — AI Agent & Engineering Notes"
SITE_DESC = "AI 에이전트 아키텍처, 컨텍스트 엔지니어링, 최신 연구를 실무 비용과 구현 기준으로 검증하는 기술 노트입니다."

COMPARISON_TABLE_HTML = """<div tabindex="0" role="region" aria-labelledby="memory-comparison-caption" class="table-wrapper">
  <table style="--label-2: '원본 로그 직접 검색 (SQL+FTS5)'; --label-3: '정제된 LLM-Wiki + 원본 로그';">
    <caption id="memory-comparison-caption">원본 로그 단독 검색과 LLM-Wiki 2계층 아키텍처의 실무 비용·정확성 비교</caption>
    <thead>
      <tr>
        <th scope="col">비교 항목</th>
        <th scope="col">원본 로그 직접 검색 (<code>SQL + FTS5</code> 단독)</th>
        <th scope="col">정제된 LLM-Wiki + 원본 로그 계층</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">쓰기 시점 비용</th>
        <td>거의 0 (로그 append만 수행)</td>
        <td>유휴 시간에 경량·배치 파이프라인으로 1회 정제</td>
      </tr>
      <tr>
        <th scope="row">읽기 탐색 턴 수</th>
        <td>평균 3~6턴 (키워드 재질의 + 원문 필터링)</td>
        <td>대부분 1턴 (정본 문서 즉시 조회)</td>
      </tr>
      <tr>
        <th scope="row">읽기당 유입 토큰</th>
        <td>수만 토큰 (실패한 가설·에러 덤프 포함)</td>
        <td>2,000~4,000토큰 내외 (결정·근거·원본 위치만 포함)</td>
      </tr>
      <tr>
        <th scope="row">반복 조회 총비용</th>
        <td>조회 횟수(<code>N</code>)에 비례해 프론티어 토큰 누적 증가</td>
        <td>조회가 반복될수록 초기 정제 비용이 빠르게 상쇄</td>
      </tr>
      <tr>
        <th scope="row">과거 결정 변경 추적</th>
        <td>폐기된 논의와 최신 결정이 함께 검색됨</td>
        <td>정본에 대체 이력(<code>revises</code>)과 현재 유효 상태 명시</td>
      </tr>
    </tbody>
  </table>
</div>"""

ARCHITECTURE_SVG_HTML = """<figure class="diagram-figure">
  <svg viewBox="0 0 760 230" role="img" aria-label="불변 원본 로그(SQLite FTS5) 위에 LLM-Wiki 읽기 캐시를 얹은 2계층 메모리 흐름도" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="currentColor" />
      </marker>
    </defs>
    <rect x="16" y="26" width="185" height="68" rx="8" fill="none" stroke="currentColor" stroke-opacity="0.45" stroke-width="1.5" />
    <text x="108" y="55" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">코딩 에이전트 세션</text>
    <text x="108" y="76" text-anchor="middle" fill="currentColor" fill-opacity="0.72" font-size="11.5">대화 · 도구 호출 · 에러 로그</text>

    <rect x="284" y="26" width="212" height="68" rx="8" fill="none" stroke="currentColor" stroke-opacity="0.6" stroke-width="1.5" />
    <text x="390" y="54" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">raw/ 불변 원본 로그</text>
    <text x="390" y="76" text-anchor="middle" fill="currentColor" fill-opacity="0.72" font-size="11.5">바이트 보존 + SQLite FTS5</text>

    <rect x="556" y="26" width="188" height="68" rx="8" fill="none" stroke="var(--accent)" stroke-width="2" />
    <text x="650" y="54" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">wiki/ 정본 캐시 뷰</text>
    <text x="650" y="76" text-anchor="middle" fill="currentColor" fill-opacity="0.75" font-size="11.5">요약 · 대체 이력 · 1-hop 경로</text>

    <rect x="284" y="142" width="212" height="64" rx="8" fill="none" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.5" />
    <text x="390" y="170" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">새 세션의 프론티어 모델</text>
    <text x="390" y="191" text-anchor="middle" fill="currentColor" fill-opacity="0.72" font-size="11.5">작업 컨텍스트 예산 보호</text>

    <line x1="201" y1="60" x2="278" y2="60" stroke="currentColor" stroke-opacity="0.7" stroke-width="1.5" marker-end="url(#arrow)" />
    <text x="240" y="50" text-anchor="middle" fill="currentColor" fill-opacity="0.75" font-size="10.5">무손실 기록</text>

    <line x1="496" y1="60" x2="550" y2="60" stroke="currentColor" stroke-opacity="0.7" stroke-width="1.5" marker-end="url(#arrow)" />
    <text x="523" y="50" text-anchor="middle" fill="currentColor" fill-opacity="0.75" font-size="10.5">유휴 정제</text>

    <path d="M 496 172 Q 650 172 650 100" fill="none" stroke="var(--accent)" stroke-width="1.8" marker-end="url(#arrow)" />
    <text x="615" y="156" text-anchor="middle" fill="var(--accent)" font-size="11" font-weight="600">1차 조회 (90% · 1턴)</text>

    <line x1="390" y1="142" x2="390" y2="100" stroke="currentColor" stroke-opacity="0.65" stroke-dasharray="4 3" stroke-width="1.5" marker-end="url(#arrow)" />
    <text x="330" y="124" text-anchor="middle" fill="currentColor" fill-opacity="0.75" font-size="10.5">원문 검증 시만 2차 조회</text>
  </svg>
  <figcaption>그림 1. 불변 원본 로그(Disk)를 보존한 채 LLM-Wiki를 읽기 전용 캐시(L1)로 두는 2계층 에이전트 메모리</figcaption>
</figure>"""

MEMORISE_BENCHMARK_HTML = """<figure class="diagram-figure">
  <img src="/assets/memorise-benchmark.svg" width="1200" height="600" loading="lazy" alt="Memorise 2계층 에이전트 메모리 벤치마크: 손익분기점 N*=2.19x 누적 토큰 곡선, 공식 ACL 2024 LoCoMo 1,982문항 평가, 500만 토큰 로컬 스케일 지연 시간" />
  <figcaption>그림 2. 초기 L1 컴파일 토큰을 모두 포함한 손익분기 곡선(N* = 2.19x), 공식 ACL 2024 LoCoMo 공개 벤치마크(1,982문항), 500만 토큰 온디스크 레이턴시 실측 결과</figcaption>
</figure>"""


def write_og_png(dest: Path, width: int = 1200, height: int = 630) -> None:
    """Generate a clean 1200x630 dark-editorial PNG OG card without external deps."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            if 74 <= y < 82 and 88 <= x < 248:
                r, g, b = (96, 165, 250)
            elif x in (48, width - 49) or y in (48, height - 49):
                if 48 <= x <= width - 49 and 48 <= y <= height - 49:
                    r, g, b = (37, 43, 52)
                else:
                    r, g, b = (13, 15, 18)
            else:
                r, g, b = (13, 15, 18)
            row.extend((r, g, b))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    dest.write_bytes(png)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not match:
        raise ValueError("Missing YAML frontmatter")
    fm_raw, body = match.groups()
    meta: dict = {"tags": []}
    current_list_key = None
    for line in fm_raw.splitlines():
        if not line.strip():
            continue
        if line.startswith("  - ") and current_list_key:
            meta[current_list_key].append(line[4:].strip().strip('"'))
            continue
        current_list_key = None
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if not v:
                meta[k] = []
                current_list_key = k
            else:
                meta[k] = v.strip('"')
    return meta, body


# This site supports a small Markdown subset. Parse tokens in the source, never
# run formatting substitutions over HTML or the contents of a code span.
TOKEN = re.compile(r"\\[\\`*\[\]()|]|`+|\*{2,}|\[([^\[\]\n]+)\]\(|\{\{[A-Z_]+\}\}")
FENCE = re.compile(r"(`{3,})([\w.+-]*)")
ITEM = re.compile(r"(-|\d+\.)\s+(.+)")
SHORTCODES = {
    "{{COMPARISON_TABLE}}": COMPARISON_TABLE_HTML,
    "{{ARCHITECTURE_DIAGRAM}}": ARCHITECTURE_SVG_HTML,
    "{{MEMORISE_BENCHMARK_CHART}}": MEMORISE_BENCHMARK_HTML,
}


def link_target(text: str, start: int, line: int) -> tuple[str, int]:
    """Read a URL including balanced parentheses, but never raw HTML attributes."""
    depth = 1
    for i in range(start, len(text)):
        char = text[i]
        if char.isspace() or char in '"<>\\' or ord(char) < 32:
            break
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                url = text[start:i]
                if re.match(r"https?://[^/]+|/(?!/)", url):
                    return url, i + 1
                break
    raise ValueError(f"line {line}: invalid or unclosed link (expected https://, http:// or /path)")


def inline_md(text: str, line: int = 1) -> str:
    out = []
    strong = None
    pos = 0
    while match := TOKEN.search(text, pos):
        start = match.start()
        # Preserve soft line breaks as spaces, keeping source lines for lint.
        out.append(html.escape(text[pos:start].replace("\n", " "), quote=False))
        here = line + text.count("\n", 0, start)
        pos = match.end()
        token = match[0]
        if token.startswith("\\"):
            out.append(token[1])
        elif token.startswith("`"):
            end = re.compile(r"(?<!`)" + token + r"(?!`)").search(text, pos)
            if not end:
                raise ValueError(f"line {here}: unclosed inline code")
            code = text[pos:end.start()].replace("\n", " ")
            out.append(f"<code>{html.escape(code, quote=False)}</code>")
            pos = end.end()
        elif token == "**":
            if strong is None:
                if pos == len(text) or text[pos].isspace():
                    raise ValueError(f"line {here}: expected text after **")
                strong = here
                out.append("<strong>")
            else:
                if text[start - 1].isspace():
                    raise ValueError(f"line {here}: unexpected whitespace before closing **")
                strong = None
                out.append("</strong>")
        elif token.startswith("["):
            url, pos = link_target(text, pos, here)
            label = inline_md(match[1], here)
            rel = '' if url.startswith("/") else ' rel="noopener noreferrer"'
            out.append(f'<a href="{html.escape(url)}"{rel}>{label}</a>')
        else:
            raise ValueError(f"line {here}: unsupported Markdown token {token!r}")
    if strong is not None:
        raise ValueError(f"line {strong}: unclosed ** emphasis")
    out.append(html.escape(text[pos:].replace("\n", " "), quote=False))
    return "".join(out)


def render_table(rows: list[str], line: int) -> str:
    cells = []
    for offset, row in enumerate(rows):
        if not row.endswith("|"):
            raise ValueError(f"line {line + offset}: table rows must end with |")
        values = [s.strip() for s in re.split(r"(?<!\\)\|", row[1:-1])]
        if cells and len(values) != len(cells[0]):
            raise ValueError(f"line {line + offset}: inconsistent number of table cells")
        cells.append(values)
    if len(cells) < 2 or not all(re.fullmatch("-{3,}", x) for x in cells[1]):
        raise ValueError(f"line {line + 1}: expected | --- | table separator")
    if len(cells) < 3 or not all(cells[0]):
        raise ValueError(f"line {line}: table needs headers and at least one data row")
    headers = "".join(f'<th scope="col">{inline_md(x, line)}</th>' for x in cells[0])
    out = [f'<table class="results"><thead><tr>{headers}</tr></thead><tbody>']
    for offset, row in enumerate(cells[2:], 2):
        title, *values = [inline_md(x, line + offset) for x in row]
        data = "".join(f"<td>{x}</td>" for x in values)
        out.append(f'<tr><th scope="row">{title}</th>{data}</tr>')
    return "\n".join([*out, "</tbody></table>"])


def render_markdown(md: str, first_line: int = 1) -> str:
    lines = md.splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = first_line + i
        text = lines[i].strip()
        i += 1
        if not text:
            continue
        if text in SHORTCODES:
            out.append(SHORTCODES[text])
        elif text.startswith("```"):
            fence = FENCE.fullmatch(text)
            if not fence:
                raise ValueError(f"line {line}: invalid code fence")
            marker, lang = fence.groups()
            start = i
            while i < len(lines) and lines[i].strip() != marker:
                i += 1
            if i == len(lines):
                raise ValueError(f"line {line}: unclosed code fence")
            code = html.escape("\n".join(lines[start:i]))
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{code}</code></pre>")
            i += 1
        elif text.startswith(("## ", "### ")):
            level, heading = text.split(" ", 1)
            tag = f"h{len(level)}"
            out.append(f"<{tag}>{inline_md(heading.strip(), line)}</{tag}>")
        elif text.startswith("|"):
            rows = [text]
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            out.append(render_table(rows, line))
        elif item := ITEM.fullmatch(text):
            tag = "ul" if item[1] == "-" else "ol"
            out.append(f"<{tag}>")
            while item:
                item_line = first_line + i - 1
                parts = [item[2]]
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip():
                    if ITEM.fullmatch(lines[i].strip()):
                        raise ValueError(f"line {first_line + i}: nested lists are not supported")
                    parts.append(lines[i].strip())
                    i += 1
                content = inline_md("\n".join(parts), item_line)
                out.append(f"<li>{content}</li>")
                item = ITEM.fullmatch(lines[i].strip()) if i < len(lines) else None
                if not item or (item[1] == "-") != (tag == "ul"):
                    break
                i += 1
            out.append(f"</{tag}>")
        else:
            if text.startswith(("# ", "####", "{{", "~~~", "> ", "* ", "+ ")):
                raise ValueError(f"line {line}: unsupported block or unknown shortcode")
            parts = [text]
            while i < len(lines):
                part = lines[i].strip()
                if not part or part.startswith(("##", "```", "{{", "|")) or ITEM.fullmatch(part):
                    break
                parts.append(part)
                i += 1
            content = inline_md("\n".join(parts), line)
            out.append(f"<p>{content}</p>")
    return "\n".join(out)


def page_shell(
    *,
    title: str,
    description: str,
    canonical: str,
    og_type: str,
    json_ld: dict,
    body_html: str,
    css_href: str,
) -> str:
    og_image = f"{BASE_URL}/assets/og-default.png"
    ld_str = json.dumps(json_ld, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}">
  <link rel="canonical" href="{html.escape(canonical)}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(description)}">
  <meta property="og:url" content="{html.escape(canonical)}">
  <meta property="og:image" content="{og_image}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title)}">
  <meta name="twitter:description" content="{html.escape(description)}">
  <meta name="twitter:image" content="{og_image}">
  <link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
  <link rel="alternate" type="application/rss+xml" title="{SITE_NAME}" href="{BASE_URL}/feed.xml">
  <link rel="stylesheet" href="{css_href}">
  <script type="application/ld+json">
{ld_str}
  </script>
</head>
<body>
  <div class="shell">
    <header class="masthead">
      <a class="brand" href="/">ai.at.open</a>
      <nav class="nav-links" aria-label="주요 메뉴">
        <a href="/">글 목록</a>
        <a href="/feed.xml">RSS</a>
        <a href="https://github.com/ai-at-open" rel="noopener noreferrer">GitHub</a>
      </nav>
    </header>
    <main>
{body_html}
    </main>
    <footer class="site-footer">
      <span>© 2026 ai.at.open</span>
      <span>AI Agents · Context Engineering · Systems</span>
    </footer>
  </div>
</body>
</html>
"""


def render_site() -> dict[Path, str]:
    """Validate every post before changing any checked-in output."""
    pages = {ROOT / ".nojekyll": ""}
    posts = []
    for md_path in sorted((ROOT / "content" / "posts").glob("*.md"), reverse=True):
        source = md_path.read_text(encoding="utf-8")
        try:
            meta, md_body = parse_frontmatter(source)
            for field in ("title", "slug", "date", "description"):
                if not isinstance(meta.get(field), str) or not meta[field].strip():
                    raise ValueError(f"missing frontmatter field {field}")
            slug = meta["slug"]
            output = ROOT / "posts" / slug / "index.html"
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or output in pages:
                raise ValueError(f"invalid or duplicate slug {slug!r}")
            first_line = source.count("\n", 0, len(source) - len(md_body)) + 1
            article_html = render_markdown(md_body, first_line)
            if not article_html:
                raise ValueError("empty post")
        except ValueError as exc:
            raise ValueError(f"{md_path.relative_to(ROOT)}: {exc}") from exc
        canonical = f"{BASE_URL}/posts/{slug}/"
        tags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in meta.get("tags", []))
        post_body = f"""      <article>
        <header>
          <div class="post-meta">
            <time datetime="{html.escape(meta['date'])}">{html.escape(meta['date'])}</time>
            <span>·</span>
            <span>ai.at.open</span>
          </div>
          <h1>{html.escape(meta['title'])}</h1>
          <div class="tag-row">{tags_html}</div>
        </header>
        <div class="prose">
{article_html}
        </div>
      </article>"""
        json_ld = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": meta["title"],
            "description": meta["description"],
            "datePublished": meta["date"],
            "dateModified": meta["date"],
            "inLanguage": "ko",
            "author": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL},
            "mainEntityOfPage": canonical,
        }
        seo_title = meta.get("seo_title", f"{meta['title']} - {SITE_NAME}")
        pages[output] = page_shell(
            title=seo_title,
            description=meta["description"],
            canonical=canonical,
            og_type="article",
            json_ld=json_ld,
            body_html=post_body,
            css_href="/assets/styles.css",
        )
        posts.append({**meta, "canonical": canonical})

    cards = []
    for p in posts:
        cards.append(
            f"""        <li class="post-card">
          <div class="post-meta">
            <time datetime="{html.escape(p['date'])}">{html.escape(p['date'])}</time>
          </div>
          <h2><a href="/posts/{html.escape(p['slug'])}/">{html.escape(p['title'])}</a></h2>
          <p>{html.escape(p['description'])}</p>
        </li>"""
        )

    home_body = f"""      <section class="home-intro">
        <h1>AI 에이전트와 컨텍스트 엔지니어링 실무 노트</h1>
        <p>{html.escape(SITE_DESC)}</p>
      </section>
      <ul class="post-list">
{chr(10).join(cards)}
      </ul>"""

    home_ld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": SITE_NAME,
        "url": f"{BASE_URL}/",
        "description": SITE_DESC,
        "inLanguage": "ko",
    }
    pages[ROOT / "index.html"] = page_shell(
        title="AI 에이전트 기술 노트 - ai.at.open",
        description=SITE_DESC,
        canonical=f"{BASE_URL}/",
        og_type="website",
        json_ld=home_ld,
        body_html=home_body,
        css_href="/assets/styles.css",
    )

    urls = [f"{BASE_URL}/"] + [p["canonical"] for p in posts]
    sitemap_items = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>2026-12-19</lastmod></url>" for u in urls
    )
    pages[ROOT / "sitemap.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sitemap_items}\n</urlset>\n'
    )
    pages[ROOT / "robots.txt"] = (
        f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n"
    )
    llms_posts = "\n".join(f"- [{p['title']}]({p['canonical']}): {p['description']}" for p in posts)
    pages[ROOT / "llms.txt"] = (
        f"# {SITE_NAME}\n\n> {SITE_DESC}\n\n## Articles\n{llms_posts}\n"
    )
    rss_items = "\n".join(
        f"""    <item>
      <title>{html.escape(p['title'])}</title>
      <link>{p['canonical']}</link>
      <guid>{p['canonical']}</guid>
      <description>{html.escape(p['description'])}</description>
      <pubDate>Sat, 19 Dec 2026 00:00:00 +0900</pubDate>
    </item>"""
        for p in posts
    )
    pages[ROOT / "feed.xml"] = (
        f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{SITE_NAME}</title>
    <link>{BASE_URL}/</link>
    <description>{html.escape(SITE_DESC)}</description>
    <language>ko</language>
{rss_items}
  </channel>
</rss>
"""
    )

    return pages


def build(*, check: bool = False) -> None:
    pages = render_site()
    if check:
        stale = [str(path.relative_to(ROOT)) for path, text in pages.items()
                 if not path.exists() or path.read_text(encoding="utf-8") != text]
        if stale:
            raise ValueError("run python3 scripts/build.py to refresh: " + ", ".join(stale))
        print("Markdown and generated pages match.")
        return
    write_og_png(ROOT / "assets" / "og-default.png")
    for path, text in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate posts and detect stale pages without writing")
    try:
        build(check=parser.parse_args().check)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")

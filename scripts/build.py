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
  <table style="--label-2: '원문 단독 검색 (SQLite FTS5)'; --label-3: 'Memorise v0.2.0 (원문 + 출처 연결 위키)';">
    <caption id="memory-comparison-caption">원문 단독 검색(SQLite FTS5)과 Memorise v0.2.0(원문 + 출처 연결 위키)의 동작 특성 비교</caption>
    <thead>
      <tr>
        <th scope="col">비교 항목</th>
        <th scope="col">원문 단독 검색 (<code>SQLite FTS5</code>)</th>
        <th scope="col">Memorise v0.2.0 (원문 FTS5 + 출처 연결 위키)</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">기록·정리 비용</th>
        <td>원문 추가 및 FTS5 색인 (LLM 호출 0회)</td>
        <td>명시적 결정(<code>Decision:</code>) 컴파일 및 로컬 주기 정리 (기본 경로 LLM 호출 0회)</td>
      </tr>
      <tr>
        <th scope="row">동일 예산(500토큰) 회수율</th>
        <td>LoCoMo 1,982문항 평균 61.56% (과거 세부 발화 탐색에 유리)</td>
        <td>LoCoMo 1,982문항 평균 59.00% (개발 질의 7문항 1건 제한 시 6/7 대 5/7)</td>
      </tr>
      <tr>
        <th scope="row">변경된 결정 충돌 감지</th>
        <td>폐기된 초기 결정과 최신 수정 기록이 구분 없이 함께 검색됨</td>
        <td>위키 인용 시점 이후의 같은 도메인 원문을 대조해 <code>review_required</code>와 줄 번호 표시</td>
      </tr>
      <tr>
        <th scope="row">장기 누적 시 자동 주입 제어</th>
        <td>별도 상한 없음 (검색 결과 분량과 에이전트 재질의에 의존)</td>
        <td>프로젝트 50K · 도메인 15K · 90일 미사용 제외 · 일일 3K 상한으로 자동 전달 제한</td>
      </tr>
      <tr>
        <th scope="row">적합한 사용처</th>
        <td>단발성 에러 코드, 수집기 포트 번호, 과거 대화 원문 확인</td>
        <td>새 세션마다 반복 적용되고 나중에 바뀔 수 있는 프로젝트 규칙·설정 관리</td>
      </tr>
    </tbody>
  </table>
</div>"""

ARCHITECTURE_SVG_HTML = """<figure class="diagram-figure">
  <svg viewBox="0 0 760 236" role="img" aria-label="불변 원문(L2 SQLite FTS5)의 줄 번호를 인용해 활성 결정(L1 위키)을 유지하고 이후 원문과 충돌을 대조하는 Memorise v0.2.0 흐름도" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="currentColor" />
      </marker>
    </defs>
    <rect x="14" y="24" width="188" height="70" rx="8" fill="none" stroke="currentColor" stroke-opacity="0.48" stroke-width="1.5" />
    <text x="108" y="53" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">코딩 에이전트 세션</text>
    <text x="108" y="75" text-anchor="middle" fill="currentColor" fill-opacity="0.74" font-size="11.2">결정: KEY=VALUE · 선택 대화</text>

    <rect x="276" y="24" width="214" height="70" rx="8" fill="none" stroke="currentColor" stroke-opacity="0.62" stroke-width="1.5" />
    <text x="383" y="53" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">L2: raw/ 불변 원문 + FTS5</text>
    <text x="383" y="75" text-anchor="middle" fill="currentColor" fill-opacity="0.74" font-size="11.2">0444 바이트 보존 · 비밀값 마스킹</text>

    <rect x="552" y="24" width="194" height="70" rx="8" fill="none" stroke="var(--accent)" stroke-width="2" />
    <text x="649" y="53" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">L1: wiki/ 활성 결정</text>
    <text x="649" y="75" text-anchor="middle" fill="currentColor" fill-opacity="0.76" font-size="11.2">1-hop 줄 번호 · 워킹셋 상한</text>

    <rect x="276" y="146" width="214" height="66" rx="8" fill="none" stroke="currentColor" stroke-opacity="0.58" stroke-width="1.5" />
    <text x="383" y="175" text-anchor="middle" fill="currentColor" font-size="13.5" font-weight="700">다음 코딩 세션 조회</text>
    <text x="383" y="196" text-anchor="middle" fill="currentColor" fill-opacity="0.74" font-size="11.2">일일 훅 상한 · 직접 recall</text>

    <line x1="202" y1="59" x2="270" y2="59" stroke="currentColor" stroke-opacity="0.72" stroke-width="1.5" marker-end="url(#arrow)" />
    <text x="236" y="48" text-anchor="middle" fill="currentColor" fill-opacity="0.76" font-size="10.5">무손실 기록</text>

    <line x1="490" y1="59" x2="546" y2="59" stroke="currentColor" stroke-opacity="0.72" stroke-width="1.5" marker-end="url(#arrow)" />
    <text x="518" y="48" text-anchor="middle" fill="currentColor" fill-opacity="0.76" font-size="10.5">출처 검증</text>

    <path d="M 490 179 Q 649 179 649 100" fill="none" stroke="var(--accent)" stroke-width="1.8" marker-end="url(#arrow)" />
    <text x="608" y="160" text-anchor="middle" fill="var(--accent)" font-size="10.8" font-weight="600">1. 활성 위키 + 이후 원문 대조</text>

    <line x1="383" y1="146" x2="383" y2="100" stroke="currentColor" stroke-opacity="0.68" stroke-dasharray="4 3" stroke-width="1.5" marker-end="url(#arrow)" />
    <text x="303" y="125" text-anchor="middle" fill="currentColor" fill-opacity="0.78" font-size="10.5">2. 충돌(review_required) · 원문 확인</text>
  </svg>
  <figcaption>그림 1. 불변 원문(L2)의 줄 번호를 인용해 활성 결정(L1)을 유지하고, 조회할 때 이후 원문과의 충돌 여부를 대조하는 Memorise v0.2.0 구조</figcaption>
</figure>"""

MEMORISE_BENCHMARK_HTML = """<figure class="diagram-figure">
  <img src="/assets/memorise-benchmark.svg" width="1200" height="600" loading="lazy" alt="Memorise v0.2.0 365일 모의 실험 결과: 366개 위키 중 35개 자동 전달 후보 유지(275개 90일 미사용 유휴, 56개 예산 상한 초과), 1,825회 훅 시도 중 728회 전달 및 1,092회 일일 한도 생략, 36회 설정 변경 경고·갱신" />
  <figcaption>그림 2. 365일 모의 실험에서 전체 366개 위키 중 자동 전달 후보 35개가 유지되는 과정과 1,825회 훅 조회 처리 내역, 동일 예산(500토큰) LoCoMo 회수율 및 500만 토큰 로컬 지연 시간</figcaption>
</figure>"""


_FONT_5X7: dict[str, tuple[int, ...]] = {
    "A": (0b01110, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "B": (0b11110, 0b10001, 0b10001, 0b11110, 0b10001, 0b10001, 0b11110),
    "C": (0b01111, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b01111),
    "D": (0b11110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b11110),
    "E": (0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b11111),
    "F": (0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b10000),
    "G": (0b01111, 0b10000, 0b10000, 0b10011, 0b10001, 0b10001, 0b01111),
    "H": (0b10001, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "I": (0b01110, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),
    "J": (0b00111, 0b00010, 0b00010, 0b00010, 0b10010, 0b10010, 0b01100),
    "K": (0b10001, 0b10010, 0b10100, 0b11000, 0b10100, 0b10010, 0b10001),
    "L": (0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b11111),
    "M": (0b10001, 0b11011, 0b10101, 0b10101, 0b10001, 0b10001, 0b10001),
    "N": (0b10001, 0b11001, 0b10101, 0b10011, 0b10001, 0b10001, 0b10001),
    "O": (0b01110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),
    "P": (0b11110, 0b10001, 0b10001, 0b11110, 0b10000, 0b10000, 0b10000),
    "Q": (0b01110, 0b10001, 0b10001, 0b10001, 0b10101, 0b10010, 0b01101),
    "R": (0b11110, 0b10001, 0b10001, 0b11110, 0b10100, 0b10010, 0b10001),
    "S": (0b01111, 0b10000, 0b10000, 0b01110, 0b00001, 0b00001, 0b11110),
    "T": (0b11111, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100),
    "U": (0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),
    "V": (0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01010, 0b00100),
    "W": (0b10001, 0b10001, 0b10001, 0b10101, 0b10101, 0b11011, 0b10001),
    "X": (0b10001, 0b10001, 0b01010, 0b00100, 0b01010, 0b10001, 0b10001),
    "Y": (0b10001, 0b10001, 0b01010, 0b00100, 0b00100, 0b00100, 0b00100),
    "Z": (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b10000, 0b11111),
    "0": (0b01110, 0b10001, 0b10011, 0b10101, 0b11001, 0b10001, 0b01110),
    "1": (0b00100, 0b01100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),
    "2": (0b01110, 0b10001, 0b00001, 0b00110, 0b01000, 0b10000, 0b11111),
    "3": (0b11110, 0b00001, 0b00001, 0b01110, 0b00001, 0b00001, 0b11110),
    "4": (0b00010, 0b00110, 0b01010, 0b10010, 0b11111, 0b00010, 0b00010),
    "5": (0b11111, 0b10000, 0b11110, 0b00001, 0b00001, 0b10001, 0b01110),
    "6": (0b01110, 0b10000, 0b11110, 0b10001, 0b10001, 0b10001, 0b01110),
    "7": (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b01000, 0b01000),
    "8": (0b01110, 0b10001, 0b10001, 0b01110, 0b10001, 0b10001, 0b01110),
    "9": (0b01110, 0b10001, 0b10001, 0b01111, 0b00001, 0b00001, 0b01110),
    ".": (0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b01100, 0b01100),
    ":": (0b00000, 0b01100, 0b01100, 0b00000, 0b01100, 0b01100, 0b00000),
    "-": (0b00000, 0b00000, 0b00000, 0b11111, 0b00000, 0b00000, 0b00000),
    "+": (0b00000, 0b00100, 0b00100, 0b11111, 0b00100, 0b00100, 0b00000),
    "/": (0b00001, 0b00010, 0b00010, 0b00100, 0b01000, 0b01000, 0b10000),
    ">": (0b10000, 0b01000, 0b00100, 0b00010, 0b00100, 0b01000, 0b10000),
    " ": (0, 0, 0, 0, 0, 0, 0),
}


def write_og_png(dest: Path, width: int = 1200, height: int = 630) -> None:
    """Generate a clean 1200x630 dark-editorial PNG OG card without external deps."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    stride = 1 + width * 3
    buf = bytearray((b"\x00" + bytes((13, 15, 18)) * width) * height)

    def rect(x0: int, y0: int, w: int, h: int, rgb: tuple[int, int, int]) -> None:
        x1 = min(width, max(0, x0 + w))
        y1 = min(height, max(0, y0 + h))
        x0 = max(0, x0)
        y0 = max(0, y0)
        if x1 <= x0 or y1 <= y0:
            return
        span = bytes(rgb) * (x1 - x0)
        s0 = 1 + x0 * 3
        s1 = 1 + x1 * 3
        for yy in range(y0, y1):
            base = yy * stride
            buf[base + s0 : base + s1] = span

    def frame(x0: int, y0: int, w: int, h: int, t: int, rgb: tuple[int, int, int]) -> None:
        rect(x0, y0, w, t, rgb)
        rect(x0, y0 + h - t, w, t, rgb)
        rect(x0, y0, t, h, rgb)
        rect(x0 + w - t, y0, t, h, rgb)

    def text(x0: int, y0: int, label: str, scale: int, rgb: tuple[int, int, int]) -> None:
        cx = x0
        for ch in label.upper():
            glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
            for ry, bits in enumerate(glyph):
                if bits:
                    for rx in range(5):
                        if bits & (1 << (4 - rx)):
                            rect(cx + rx * scale, y0 + ry * scale, scale, scale, rgb)
            cx += 6 * scale

    # Outer editorial border and top accent bar
    frame(44, 44, width - 88, height - 88, 2, (36, 44, 58))
    rect(88, 84, 152, 6, (96, 165, 250))

    # Header & Hero Title
    text(88, 114, "AI.AT.OPEN  /  ENGINEERING NOTES", 3, (96, 165, 250))
    text(88, 172, "AI.AT.OPEN", 9, (248, 250, 252))
    text(88, 262, "AI AGENTS  .  CONTEXT ENGINEERING  .  SYSTEMS", 3, (148, 163, 184))

    # 3 Architectural Focus Cards
    cards = (
        (88, "AGENT ARCHITECTURE", "LOCAL SYSTEMS", (56, 189, 248)),
        (434, "CONTEXT BUDGETS", "EMPIRICAL NOTES", (52, 211, 153)),
        (780, "REPRODUCIBLE", "BENCHMARKS", (245, 158, 11)),
    )
    for cx, line1, line2, accent in cards:
        rect(cx, 336, 332, 134, (20, 26, 38))
        frame(cx, 336, 332, 134, 2, (38, 49, 68))
        rect(cx, 336, 332, 5, accent)
        text(cx + 26, 372, line1, 3, (241, 245, 249))
        text(cx + 26, 414, line2, 3, accent)

    # Bottom metadata strip
    rect(88, 512, width - 176, 2, (30, 38, 52))
    text(88, 536, "AI-AT-OPEN.GITHUB.IO   .   GITHUB.COM/AI-AT-OPEN", 2, (148, 163, 184))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(buf), 9)) + chunk(b"IEND", b"")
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


def is_draft(meta: dict) -> bool:
    raw = meta.get("draft", "false")
    if not isinstance(raw, str) or raw.lower() not in ("true", "false"):
        raise ValueError("draft must be true or false")
    return raw.lower() == "true"


def render_site(posts_dir: Path | None = None) -> dict[Path, str]:
    """Validate every post before changing any checked-in output."""
    source_dir = posts_dir or (ROOT / "content" / "posts")
    pages = {ROOT / ".nojekyll": ""}
    posts = []
    seen_slugs: set[str] = set()
    for md_path in sorted(source_dir.glob("*.md"), reverse=True):
        source = md_path.read_text(encoding="utf-8")
        try:
            meta, md_body = parse_frontmatter(source)
            for field in ("title", "slug", "date", "description"):
                if not isinstance(meta.get(field), str) or not meta[field].strip():
                    raise ValueError(f"missing frontmatter field {field}")
            draft = is_draft(meta)
            slug = meta["slug"]
            output = ROOT / "posts" / slug / "index.html"
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in seen_slugs:
                raise ValueError(f"invalid or duplicate slug {slug!r}")
            seen_slugs.add(slug)
            first_line = source.count("\n", 0, len(source) - len(md_body)) + 1
            article_html = render_markdown(md_body, first_line)
            if not article_html:
                raise ValueError("empty post")
        except ValueError as exc:
            label = md_path.relative_to(ROOT) if md_path.is_relative_to(ROOT) else md_path.name
            raise ValueError(f"{label}: {exc}") from exc
        if draft:
            continue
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

    post_list_html = (
        f"""      <ul class="post-list">
{chr(10).join(cards)}
      </ul>"""
        if cards
        else '      <p class="empty-state">새 기술 노트를 준비 중입니다.</p>'
    )
    home_body = f"""      <section class="home-intro">
        <h1>AI 에이전트와 컨텍스트 엔지니어링 실무 노트</h1>
        <p>{html.escape(SITE_DESC)}</p>
      </section>
{post_list_html}"""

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
    llms_posts = (
        "\n".join(f"- [{p['title']}]({p['canonical']}): {p['description']}" for p in posts)
        if posts
        else "- 새 기술 노트를 준비 중입니다."
    )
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
    orphans = sorted(p for p in (ROOT / "posts").glob("*/index.html") if p not in pages)
    if check:
        stale = [str(path.relative_to(ROOT)) for path, text in pages.items()
                 if not path.exists() or path.read_text(encoding="utf-8") != text]
        stale.extend(str(path.relative_to(ROOT)) for path in orphans)
        if stale:
            raise ValueError("run python3 scripts/build.py to refresh: " + ", ".join(stale))
        print("Markdown and generated pages match.")
        return
    write_og_png(ROOT / "assets" / "og-default.png")
    for orphan in orphans:
        orphan.unlink(missing_ok=True)
        if orphan.parent.exists() and not any(orphan.parent.iterdir()):
            orphan.parent.rmdir()
    posts_root = ROOT / "posts"
    if posts_root.exists() and not any(posts_root.iterdir()):
        posts_root.rmdir()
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

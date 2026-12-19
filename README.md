# ai.at.open — Engineering Notes

[ai.at.open](https://ai-at-open.github.io) publishes Korean engineering notes on AI agents, context engineering, and runtime architectures.

## Write and verify a post

1. Add a Markdown file in `content/posts/` with `title`, `slug`, `date`, `description` and optional `seo_title` and `tags` in the existing front matter format.
2. Run `python3 scripts/build.py` or `make build`. The generator uses only the Python standard library. It validates all posts before writing any pages.
3. Run `make check` before sharing. This runs markdownlint-cli2 (Node.js 22+ and npx), checks the generated files, and runs the Python regression tests.

Use `make lint` for Markdown only. Use `python3 scripts/build.py --check` for an offline, read-only check of the renderer and generated pages.
Commit refreshed HTML, RSS and `llms.txt` alongside the source when they change.

## Markdown supported by the builder

The page title supplies the H1. Use H2 or H3 for sections, paragraphs, flat numbered or dash lists, fenced code blocks and pipe tables.
Start and end table rows with a pipe, use `---` for separators and escape literal pipes as `\|`.
The first column contains row headers. An indented continuation wraps a long list item.

Use `**bold**`, inline code, and links with HTTP(S) or root-relative URLs.
For example, **paths like `wiki/*.md` or a variable like `N*`** can appear in a bold phrase.
Put literal double asterisks inside code. Avoid raw HTML and nested lists.
Keep headings within 80 characters and wrap long prose at 160 characters, keeping each link intact.
The first article also uses standalone build directives for its original diagrams and comparison table.

## Unpublished work

`draft: true` only excludes posts from generated pages. This public repository also serves tracked source files and assets directly.
Keep unpublished Markdown and images untracked. Check `git status --ignored` before staging.
When ready, clear the draft flag, remove the matching ignore entries, rebuild, and include every referenced asset.

"""Generate the docs-site changelog page from CHANGELOG.md.

`docs-site/docs/changelog.md` is served at https://veloxquant.dev/docs/changelog
(navbar link in `docs-site/docusaurus.config.ts`, `/changelog` redirect in
`netlify.toml`). It used to be a hand-copied snapshot of CHANGELOG.md and
drifted: the page still showed v0.42.0 while the package was on 0.96.x (#988).
This script regenerates the whole page from CHANGELOG.md -- exactly like
`docs_sphinx/changelog.md` includes the file -- so the two cannot disagree.

Where it runs:
  * `.github/workflows/release.yml` runs it in the release commit, so the page
    picks up each release's new section with no manual edit.
  * `.github/workflows/changelog-sync.yml` runs it with `--check` on every PR
    that touches CHANGELOG.md, so an edit that does not regenerate the page
    fails CI instead of silently drifting.

Why the generated page opts in to CommonMark: Docusaurus parses `.md` files as
MDX, and CHANGELOG.md is not valid MDX -- bare `{...}` is a JS expression (so
`{1,2}` would be evaluated and `{-0.798, +0.798}` fails to compile) and
`<!-- ... -->` comments are not supported. The `mdx: {format: md}` front
matter is Docusaurus' documented per-file CommonMark opt-in
(https://docusaurus.io/docs/markdown-features/react), so the changelog text is
parsed as plain Markdown and no escaping or rewriting of prose is needed.

Usage:
    python scripts/generate_site_changelog.py          # write the page
    python scripts/generate_site_changelog.py --check  # fail if it is stale
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = ROOT / "CHANGELOG.md"
OUTPUT = ROOT / "docs-site/docs/changelog.md"
REPO_URL = "https://github.com/rajveer43/VeloxQuant-MLX"

# Preserved from the hand-written page so the route (/docs/changelog), the
# sidebar label and the metadata search engines see do not change. The comment
# on `mdx: format: md` is emitted into the file on purpose: it is the one thing
# about this generated page that is not obvious from CHANGELOG.md.
FRONT_MATTER = """\
---
id: changelog
title: Changelog
sidebar_label: Changelog
slug: /changelog
description: Version history and release notes for VeloxQuant-MLX, documenting new quantization/eviction methods, Metal kernel additions, bug fixes, and honest-scope caveats for each release.
keywords: [changelog, release notes, version history, veloxquant-mlx]
# Generated from ../CHANGELOG.md by scripts/generate_site_changelog.py -- do not
# edit by hand. CommonMark mode (instead of MDX) lets the changelog text be
# embedded verbatim, braces and HTML comments included.
mdx:
  format: md
---
"""

# `[text](target)` where target is a relative path: not an absolute URL, not an
# in-page `#anchor`, not a `mailto:` link. CHANGELOG.md links to sibling repo
# files (RELEASE_NOTES.md) and figure directories that do not exist on the docs
# site, so point them at GitHub instead. Anchors are left alone: Docusaurus
# slugs headings with the same github-slugger algorithm GitHub uses.
RELATIVE_LINK = re.compile(r"\]\((?P<target>(?!#|https?://|mailto:)[^)\s]+)\)")


def rewrite_relative_links(text: str) -> str:
    """Point relative link targets at the GitHub repo instead of the docs site."""

    def replace(match: re.Match[str]) -> str:
        target = match["target"]
        kind = "tree" if target.endswith("/") else "blob"
        return f"]({REPO_URL}/{kind}/master/{target})"

    return RELATIVE_LINK.sub(replace, text)


def render() -> str:
    """Return the full page: front matter plus the CHANGELOG body."""
    body = rewrite_relative_links(CHANGELOG.read_text())
    return FRONT_MATTER + "\n" + body.lstrip("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if the page is out of date instead of writing it.",
    )
    args = parser.parse_args()

    rendered = render()
    output_rel = OUTPUT.relative_to(ROOT)

    if args.check:
        current = OUTPUT.read_text() if OUTPUT.exists() else ""
        if current != rendered:
            sys.stdout.writelines(
                difflib.unified_diff(
                    current.splitlines(keepends=True),
                    rendered.splitlines(keepends=True),
                    fromfile=str(output_rel),
                    tofile=f"{output_rel} (regenerated)",
                )
            )
            print(
                f"\n{output_rel} is out of date with CHANGELOG.md.\n"
                "Run `python scripts/generate_site_changelog.py` and commit the result.",
                file=sys.stderr,
            )
            raise SystemExit(1)
        print(f"{output_rel} is up to date.")
        return

    OUTPUT.write_text(rendered)
    print(f"Wrote {output_rel}.")


if __name__ == "__main__":
    main()

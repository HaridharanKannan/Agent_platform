"""
Generic HTML content extractor.

Extracts readable text from any HTML page — documentation guides, wikis,
readmes, blog posts, web pages, etc.  Preserves heading hierarchy and code
blocks; removes navigation, footers, scripts, and other chrome.

Use ``rag.api_doc_parser`` for Sphinx-generated Python API HTML files where
you want per-symbol ``ToolSpec`` objects with typed parameter lists.  Use
this module for everything else.

Public API
----------
parse_html_to_text(path)   -> str
    Extract plain text from a single HTML file.  Returns empty string on error.

extract_sections(path)     -> list[Section]
    Split the page into heading-anchored sections.  Each Section has
    title, level, and body text — useful for finer-grained chunking.

collect_html_files(root, pattern) -> list[Path]
    List HTML files under *root* matching *pattern*, sorted by name.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

try:
    from bs4 import BeautifulSoup, Tag, NavigableString
    _BS4 = True
except ImportError:
    _BS4 = False
    logger.warning("beautifulsoup4 not installed — falling back to basic HTML stripper. "
                   "Run: pip install beautifulsoup4")


# ── Data model ─────────────────────────────────────────────────────────────────

@dataclass
class Section:
    """A heading-anchored section of an HTML document."""
    title: str      # heading text (empty for preamble before the first heading)
    level: int      # h1=1, h2=2, … h6=6; 0 for preamble
    body:  str      # plain-text body that follows this heading


# ── Internal helpers ────────────────────────────────────────────────────────────

# Tags whose entire subtree should be dropped
_STRIP_TAGS = {
    "script", "style", "noscript",
    "nav", "header", "footer", "aside",
    "form", "button", "input", "select", "textarea",
    "svg", "canvas", "iframe",
    "toc",                          # Sphinx table-of-contents sidebar
}

# CSS class / id fragments that indicate sidebar / navigation regions
_NAV_PATTERNS = re.compile(
    r"\b(sidebar|toctree|nav|navigation|breadcrumb|footer|header|"
    r"search|toolbar|menu|banner|skip-link|sphinxsidebar|"
    r"related|prev-next|page-nav|bd-sidebar|bd-toc)\b",
    re.I,
)

_HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


def _is_nav_element(tag: "Tag") -> bool:
    """Return True if a tag looks like a navigation / sidebar element."""
    classes = " ".join(tag.get("class") or [])
    tid     = tag.get("id", "")
    return bool(_NAV_PATTERNS.search(classes) or _NAV_PATTERNS.search(tid))


def _clean_tag(tag: "Tag") -> None:
    """In-place: remove all stripped subtags and nav regions."""
    for el in tag.find_all(_STRIP_TAGS):
        el.decompose()
    for el in tag.find_all(True):
        if _is_nav_element(el):
            el.decompose()


def _tag_to_text(tag: "Tag") -> str:
    """Convert a BeautifulSoup tag subtree to readable plain text."""
    parts: list[str] = []

    def _walk(node) -> None:
        if isinstance(node, NavigableString):
            text = str(node)
            if text.strip():
                parts.append(text)
            elif text and parts and not parts[-1].endswith("\n"):
                parts.append(" ")
            return

        if not isinstance(node, Tag):
            return

        name = node.name.lower() if node.name else ""

        if name in _HEADING_TAGS:
            level  = int(name[1])
            prefix = "#" * level
            text   = node.get_text(separator=" ", strip=True)
            if text:
                parts.append(f"\n\n{prefix} {text}\n\n")
            return

        if name in ("pre", "code"):
            code = node.get_text()
            if code.strip():
                parts.append(f"\n```\n{code.strip()}\n```\n")
            return

        if name == "p":
            for child in node.children:
                _walk(child)
            parts.append("\n\n")
            return

        if name in ("ul", "ol"):
            for li in node.find_all("li", recursive=False):
                item_text = li.get_text(separator=" ", strip=True)
                if item_text:
                    parts.append(f"  - {item_text}\n")
            parts.append("\n")
            return

        if name == "table":
            rows = node.find_all("tr")
            for row in rows:
                cells = [c.get_text(separator=" ", strip=True)
                         for c in row.find_all(["td", "th"])]
                if any(cells):
                    parts.append(" | ".join(cells) + "\n")
            parts.append("\n")
            return

        if name in ("br",):
            parts.append("\n")
            return

        if name in ("hr",):
            parts.append("\n---\n")
            return

        for child in node.children:
            _walk(child)

    _walk(tag)
    text = "".join(parts)
    # Collapse excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _find_main_content(soup: "BeautifulSoup") -> "Tag":
    """Return the tag that most likely contains the main page content."""
    # Try semantic elements first
    for selector in (
        "main",
        "article",
        "[role='main']",
        ".document",        # Sphinx classic
        ".bd-content",      # PyData Sphinx theme
        ".rst-content",     # ReadTheDocs theme
        "#main-content",
        "#content",
        ".content",
        ".main",
        "body",
    ):
        el = soup.select_one(selector)
        if el:
            return el
    return soup


# ── Public API ──────────────────────────────────────────────────────────────────

def parse_html_to_text(path: Path) -> str:
    """Extract clean plain text from an HTML file.

    Removes navigation, scripts, styles, and sidebar elements.
    Preserves headings (with ``#`` prefix) and code blocks (triple-backtick).

    Falls back to a basic tag-stripping approach when BeautifulSoup is not
    installed.

    Returns:
        Plain text string, or empty string on parse error.
    """
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        logger.error(f"Cannot read {path}: {exc}")
        return ""

    if not _BS4:
        # Basic fallback: strip all tags
        from html.parser import HTMLParser

        class _Strip(HTMLParser):
            def __init__(self):
                super().__init__()
                self._parts: list[str] = []
                self._skip = 0

            def handle_starttag(self, tag, attrs):
                if tag in _STRIP_TAGS:
                    self._skip += 1

            def handle_endtag(self, tag):
                if tag in _STRIP_TAGS and self._skip:
                    self._skip -= 1

            def handle_data(self, data):
                if not self._skip and data.strip():
                    self._parts.append(data.strip())

        p = _Strip()
        p.feed(raw)
        return "\n".join(p._parts)

    try:
        soup    = BeautifulSoup(raw, "html.parser")
        main    = _find_main_content(soup)
        _clean_tag(main)
        return _tag_to_text(main)
    except Exception as exc:
        logger.error(f"HTML parse error {path}: {exc}")
        return ""


def extract_sections(path: Path) -> list[Section]:
    """Split an HTML page into heading-anchored sections.

    Each section contains the text that follows a heading until the next
    heading of the same or higher level.  A preamble section (level 0) is
    added for any content before the first heading.

    Returns an empty list on error or when BeautifulSoup is unavailable.
    """
    if not _BS4:
        logger.warning("extract_sections requires beautifulsoup4")
        return []

    try:
        raw  = path.read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(raw, "html.parser")
        main = _find_main_content(soup)
        _clean_tag(main)
    except Exception as exc:
        logger.error(f"extract_sections error {path}: {exc}")
        return []

    sections: list[Section]  = []
    current_title: str       = ""
    current_level: int       = 0
    current_parts: list[str] = []

    def _flush() -> None:
        body = re.sub(r"\n{3,}", "\n\n", "\n".join(current_parts)).strip()
        if body or current_title:
            sections.append(Section(title=current_title, level=current_level, body=body))

    for child in main.descendants:
        if not isinstance(child, Tag):
            continue
        name = (child.name or "").lower()
        if name not in _HEADING_TAGS:
            continue
        text = child.get_text(separator=" ", strip=True)
        if not text:
            continue
        # Collect text between previous heading and this one
        # (use the sibling chain rather than descendants for correctness)
        # We take a simpler approach: convert the whole subtree and then split
        break

    # Simpler approach: convert entire page, then split by headings
    full_text = _tag_to_text(main)
    heading_re = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)

    last_end = 0
    preamble_parts: list[str] = []

    for m in heading_re.finditer(full_text):
        # Text before first heading → preamble
        if not sections and last_end == 0:
            pre = full_text[:m.start()].strip()
            if pre:
                sections.append(Section(title="", level=0, body=pre))

        elif sections:
            # Append body to last section
            sections[-1] = Section(
                title=sections[-1].title,
                level=sections[-1].level,
                body=(sections[-1].body + "\n\n" + full_text[last_end:m.start()].strip()).strip(),
            )

        level = len(m.group(1))
        sections.append(Section(title=m.group(2).strip(), level=level, body=""))
        last_end = m.end()

    # Remainder after last heading
    if sections:
        tail = full_text[last_end:].strip()
        if tail:
            sections[-1] = Section(
                title=sections[-1].title,
                level=sections[-1].level,
                body=(sections[-1].body + "\n\n" + tail).strip(),
            )
    elif full_text.strip():
        sections.append(Section(title="", level=0, body=full_text.strip()))

    return [s for s in sections if s.body or s.title]


def collect_html_files(docs_root: Path, pattern: str = "*.html") -> list[Path]:
    """Return all HTML files in *docs_root* matching *pattern*, sorted by name."""
    if not docs_root.exists():
        logger.warning(f"Docs root not found: {docs_root}")
        return []
    files = sorted(docs_root.glob(pattern))
    logger.info(f"Found {len(files)} HTML files in {docs_root}")
    return files

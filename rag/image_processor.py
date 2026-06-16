"""
Multimodal RAG — image processing utilities.

encode_image(path, max_px) — resize to max_px on the long edge, return base64 JPEG.
get_image_info(path)       — width, height, format, size_bytes (using Pillow if available).
describe_image(path, ...)  — call Ollama vision model to generate a text description.
                             Falls back to basic metadata if vision is unavailable.

SUPPORTED_IMAGE_EXTS: set of lowercase extensions handled by this module.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Optional

from loguru import logger

SUPPORTED_IMAGE_EXTS = {
    ".png", ".jpg", ".jpeg", ".webp",
    ".gif", ".bmp", ".tiff", ".tif",
}

# Document types that benefit from rich (text + image + table + annotation) extraction
RICH_DOC_EXTS = {".pdf", ".docx", ".pptx"}

_THUMBNAIL_MAX_PX  = 512     # max side length stored in ChromaDB metadata
_FULL_MAX_PX       = 1024    # max side length sent to vision LLM
_THUMBNAIL_QUALITY = 80      # JPEG quality for thumbnail
_FULL_QUALITY      = 90      # JPEG quality for vision LLM input

_DESCRIBE_PROMPT = (
    "Describe this image comprehensively. Include:\n"
    "- What is shown (objects, people, scenes, settings)\n"
    "- All visible text (labels, titles, captions, annotations)\n"
    "- Charts, graphs, diagrams, tables and their content/values\n"
    "- Technical or domain-specific content\n"
    "- Colors, layout, and spatial relationships\n"
    "Be specific and detailed."
)


# ── Image encoding ─────────────────────────────────────────────────────────────

def encode_image(path: Path, max_px: int = _THUMBNAIL_MAX_PX, quality: int = _THUMBNAIL_QUALITY) -> str:
    """
    Open *path*, resize so the longest side ≤ max_px, encode as base64 JPEG.

    Falls back to raw base64 of the original file if Pillow is not installed.
    Returns a base64 string (no data-URI prefix).
    """
    try:
        from PIL import Image
        with Image.open(path) as img:
            img = img.convert("RGB")
            w, h = img.size
            if max(w, h) > max_px:
                scale = max_px / max(w, h)
                img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality)
            return base64.b64encode(buf.getvalue()).decode("utf-8")
    except ImportError:
        logger.warning("Pillow not installed — encoding raw image bytes (no resize)")
        return base64.b64encode(path.read_bytes()).decode("utf-8")
    except Exception as exc:
        logger.error(f"encode_image error: {exc}")
        return ""


def get_image_info(path: Path) -> dict:
    """Return basic image metadata: filename, format, size_bytes, width, height."""
    info: dict = {
        "filename":   path.name,
        "format":     path.suffix.lower().lstrip("."),
        "size_bytes": path.stat().st_size,
    }
    try:
        from PIL import Image
        with Image.open(path) as img:
            info["width"]  = img.width
            info["height"] = img.height
            info["mode"]   = img.mode
    except Exception:
        pass
    return info


# ── Vision description ─────────────────────────────────────────────────────────

async def describe_image(
    path: Path,
    vision_model: str = "llava",
    prompt: Optional[str] = None,
) -> tuple[str, str]:
    """
    Generate a text description of an image using an Ollama vision model.

    Returns (description, thumbnail_b64):
      description   — rich text, used as the RAG chunk content.
      thumbnail_b64 — small base64 JPEG for UI display (512px max).

    Falls back to a metadata-only description if the vision model is unreachable
    or unavailable, so ingestion never hard-fails due to missing LLM.
    """
    thumbnail_b64 = encode_image(path, max_px=_THUMBNAIL_MAX_PX, quality=_THUMBNAIL_QUALITY)
    full_b64      = encode_image(path, max_px=_FULL_MAX_PX,       quality=_FULL_QUALITY)

    info = get_image_info(path)
    meta_fallback = (
        f"Image file: {info['filename']}\n"
        f"Format: {info['format'].upper()}\n"
        + (f"Dimensions: {info.get('width', '?')}×{info.get('height', '?')} px\n"
           if "width" in info else "")
        + f"File size: {info['size_bytes'] // 1024} KB"
    )

    if not full_b64:
        return meta_fallback, thumbnail_b64

    try:
        from models.ollama_client import ollama_client
        description = await ollama_client.describe_image(
            image_b64   = full_b64,
            prompt      = prompt or _DESCRIBE_PROMPT,
            model       = vision_model,
        )
        if description.startswith("[Error"):
            logger.warning(f"Vision model '{vision_model}' unavailable — using metadata fallback")
            description = meta_fallback
        else:
            # Prepend image metadata as context
            description = (
                f"[Image: {info['filename']} | "
                f"{info.get('width', '?')}×{info.get('height', '?')} px | "
                f"{info['format'].upper()}]\n\n"
                + description
            )
    except Exception as exc:
        logger.warning(f"Vision description failed: {exc} — using metadata fallback")
        description = meta_fallback

    return description, thumbnail_b64


# ── Rich document parsing (text + images + tables + annotations) ───────────────

async def _describe_bytes(
    img_bytes: bytes,
    vision_model: str,
    ext: str = "png",
    label: str = "",
) -> str:
    """Encode raw image bytes and return a vision description."""
    try:
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        from models.ollama_client import ollama_client
        desc = await ollama_client.describe_image(
            image_b64=b64,
            prompt=_DESCRIBE_PROMPT,
            model=vision_model,
        )
        if desc.startswith("[Error"):
            return f"[Image{' ' + label if label else ''}: vision unavailable]"
        return f"[Image{' ' + label if label else ''}]\n{desc}"
    except Exception as exc:
        logger.warning(f"_describe_bytes failed: {exc}")
        return f"[Image{' ' + label if label else ''}: description failed]"


def _table_to_markdown(rows: list[list[str]]) -> str:
    """Convert a list-of-rows (strings) into a Markdown table."""
    if not rows:
        return ""
    col_count = max(len(r) for r in rows)
    # Pad short rows
    rows = [r + [""] * (col_count - len(r)) for r in rows]
    header = "| " + " | ".join(rows[0]) + " |"
    sep    = "| " + " | ".join(["---"] * col_count) + " |"
    body   = "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])
    return "\n".join(filter(None, [header, sep, body]))


async def _parse_pdf_rich(path: Path, vision_model: str) -> str:
    """
    Extract text, embedded images, tables, and annotations from a PDF using PyMuPDF.

    Output is structured as:
      [Page N]
      <page text>

      [Page N — Table K]
      <markdown table>

      [Page N — Image K]
      <vision description>

      [Page N — Annotations]
      <annotation text>
    """
    import fitz  # PyMuPDF

    parts: list[str] = []
    doc = fitz.open(str(path))

    for page_num, page in enumerate(doc, 1):
        page_parts: list[str] = []

        # ── Text ─────────────────────────────────────────────────────────
        text = page.get_text("text").strip()
        if text:
            page_parts.append(text)

        # ── Tables (PyMuPDF 1.23+) ────────────────────────────────────────
        try:
            for t_idx, tab in enumerate(page.find_tables(), 1):
                extracted = tab.extract()
                if extracted:
                    rows = [[str(c or "") for c in row] for row in extracted]
                    md   = _table_to_markdown(rows)
                    if md:
                        page_parts.append(f"[Page {page_num} — Table {t_idx}]\n{md}")
        except Exception:
            pass  # find_tables not available in older PyMuPDF

        # ── Embedded images ───────────────────────────────────────────────
        for img_idx, img_info in enumerate(page.get_images(full=True), 1):
            xref = img_info[0]
            try:
                base_img  = doc.extract_image(xref)
                img_bytes = base_img["image"]
                # Skip tiny icons (< 2 KB are usually decorations)
                if len(img_bytes) < 2048:
                    continue
                desc = await _describe_bytes(
                    img_bytes, vision_model,
                    ext=base_img.get("ext", "png"),
                    label=f"Page {page_num} #{img_idx}",
                )
                page_parts.append(desc)
            except Exception as exc:
                logger.debug(f"PDF image extract p{page_num}/img{img_idx}: {exc}")

        # ── Annotations (comments, highlights, sticky notes) ─────────────
        annot_texts: list[str] = []
        for annot in page.annots():
            content = annot.info.get("content", "").strip()
            title   = annot.info.get("title", "").strip()
            subtype = annot.type[1] if annot.type else ""
            if content:
                line = f"{subtype}"
                if title:
                    line += f" by {title}"
                line += f": {content}"
                annot_texts.append(line)
        if annot_texts:
            page_parts.append(
                f"[Page {page_num} — Annotations]\n" + "\n".join(annot_texts)
            )

        if page_parts:
            parts.append(f"[Page {page_num}]\n" + "\n\n".join(page_parts))

    doc.close()
    return "\n\n---\n\n".join(parts)


async def _parse_docx_rich(path: Path, vision_model: str) -> str:
    """
    Extract text, tables, embedded images, and comments from a DOCX file.
    """
    import zipfile
    import xml.etree.ElementTree as ET
    import docx

    parts: list[str] = []
    doc = docx.Document(str(path))

    # ── Paragraphs ────────────────────────────────────────────────────────
    para_text = "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
    if para_text:
        parts.append(para_text)

    # ── Tables ────────────────────────────────────────────────────────────
    for t_idx, table in enumerate(doc.tables, 1):
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        md   = _table_to_markdown(rows)
        if md:
            parts.append(f"[Table {t_idx}]\n{md}")

    # ── Embedded images (from word/media/ inside the ZIP) ─────────────────
    try:
        with zipfile.ZipFile(str(path)) as z:
            media_files = [
                n for n in z.namelist()
                if n.startswith("word/media/") and not n.endswith("/")
            ]
            for m_idx, media_name in enumerate(sorted(media_files), 1):
                ext = Path(media_name).suffix.lower().lstrip(".")
                if ext not in {"png", "jpg", "jpeg", "gif", "bmp", "webp", "tiff"}:
                    continue
                img_bytes = z.read(media_name)
                if len(img_bytes) < 2048:
                    continue
                desc = await _describe_bytes(
                    img_bytes, vision_model, ext=ext,
                    label=f"Embedded #{m_idx} ({Path(media_name).name})",
                )
                parts.append(desc)
    except Exception as exc:
        logger.warning(f"DOCX image extraction: {exc}")

    # ── Comments ──────────────────────────────────────────────────────────
    try:
        with zipfile.ZipFile(str(path)) as z:
            if "word/comments.xml" in z.namelist():
                xml_bytes = z.read("word/comments.xml")
                root = ET.fromstring(xml_bytes)
                ns   = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                comment_lines: list[str] = []
                for cmt in root.findall(".//w:comment", ns):
                    author = cmt.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}author", "")
                    text_  = " ".join(
                        t.text or "" for t in cmt.findall(".//w:t", ns)
                    ).strip()
                    if text_:
                        line = f"Comment"
                        if author:
                            line += f" by {author}"
                        line += f": {text_}"
                        comment_lines.append(line)
                if comment_lines:
                    parts.append("[Comments]\n" + "\n".join(comment_lines))
    except Exception as exc:
        logger.debug(f"DOCX comments: {exc}")

    return "\n\n".join(parts)


async def _parse_pptx_rich(path: Path, vision_model: str) -> str:
    """
    Extract text, tables, and embedded images from a PPTX file, slide by slide.
    """
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    parts: list[str] = []
    prs = Presentation(str(path))

    for slide_num, slide in enumerate(prs.slides, 1):
        slide_parts: list[str] = []

        # Slide title
        title = ""
        if slide.shapes.title and slide.shapes.title.text.strip():
            title = slide.shapes.title.text.strip()

        for s_idx, shape in enumerate(slide.shapes, 1):
            # ── Text ─────────────────────────────────────────────────────
            if shape.has_text_frame:
                txt = "\n".join(
                    p.text for p in shape.text_frame.paragraphs if p.text.strip()
                )
                if txt and txt != title:
                    slide_parts.append(txt)

            # ── Tables ───────────────────────────────────────────────────
            elif shape.has_table:
                rows = [
                    [cell.text.strip() for cell in row.cells]
                    for row in shape.table.rows
                ]
                md = _table_to_markdown(rows)
                if md:
                    slide_parts.append(f"[Table]\n{md}")

            # ── Images ───────────────────────────────────────────────────
            elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    img_bytes = shape.image.blob
                    if len(img_bytes) < 2048:
                        continue
                    ext  = shape.image.ext or "png"
                    desc = await _describe_bytes(
                        img_bytes, vision_model, ext=ext,
                        label=f"Slide {slide_num} image {s_idx}",
                    )
                    slide_parts.append(desc)
                except Exception as exc:
                    logger.debug(f"PPTX image s{slide_num}/shape{s_idx}: {exc}")

        if title or slide_parts:
            header = f"[Slide {slide_num}" + (f": {title}]" if title else "]")
            parts.append(header + "\n" + "\n\n".join(slide_parts))

    return "\n\n---\n\n".join(parts)


async def parse_document_rich(path: Path, vision_model: str = "llava") -> str:
    """
    Entry point: parse any supported document extracting text, tables,
    embedded images (described by vision LLM), and annotations/comments.

    Handles: .pdf, .docx, .pptx
    Falls back to plain-text extraction if rich parsing fails.
    """
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            return await _parse_pdf_rich(path, vision_model)
        if ext == ".docx":
            return await _parse_docx_rich(path, vision_model)
        if ext == ".pptx":
            return await _parse_pptx_rich(path, vision_model)
    except Exception as exc:
        logger.warning(f"Rich parse failed for {path.name}: {exc} — falling back to text-only")

    # Plain-text fallback (import inline to avoid circular dependency)
    from rag.collection_manager import _parse
    return _parse(path)

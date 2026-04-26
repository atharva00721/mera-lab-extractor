from __future__ import annotations

import base64
import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
DEFAULT_MAX_PDF_PAGES = 12


@dataclass
class ReportInput:
    text: str
    image_urls: list[str]
    method: str
    warnings: list[str]


def prepare_report_input(path: Path, *, text_only_pdf: bool = False) -> ReportInput:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _prepare_pdf(path, text_only_pdf=text_only_pdf)
    if suffix in IMAGE_SUFFIXES:
        return ReportInput("", [_file_to_data_url(path)], "image_vision", [])
    if suffix in {".txt", ".text"}:
        return ReportInput(path.read_text(encoding="utf-8", errors="replace"), [], "text", [])
    raise ValueError(f"Unsupported file type: {suffix}")


def _prepare_pdf(path: Path, *, text_only_pdf: bool) -> ReportInput:
    try:
        import fitz
    except ModuleNotFoundError as exc:
        raise RuntimeError("PDF input requires PyMuPDF. Run `uv sync` or `pip install pymupdf`.") from exc

    warnings: list[str] = []
    with fitz.open(path) as doc:
        if text_only_pdf:
            native_pages = [page.get_text("text").strip() for page in doc]
            return ReportInput("\n\n".join(page for page in native_pages if page), [], "pdf_text", warnings)

        max_pages = int(os.getenv("LAB_MAX_PDF_PAGES", str(DEFAULT_MAX_PDF_PAGES)))
        if len(doc) > max_pages:
            warnings.append(f"PDF has {len(doc)} pages; only first {max_pages} pages sent to vision model.")

        image_urls: list[str] = []
        zoom = float(os.getenv("LAB_PDF_RENDER_ZOOM", "2"))
        for page_index in range(min(len(doc), max_pages)):
            page = doc[page_index]
            pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            image_urls.append(_bytes_to_data_url(pixmap.tobytes("png"), "image/png"))

        return ReportInput("", image_urls, "pdf_vision", warnings)


def _file_to_data_url(path: Path) -> str:
    mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return _bytes_to_data_url(path.read_bytes(), mime_type)


def _bytes_to_data_url(data: bytes, mime_type: str) -> str:
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"

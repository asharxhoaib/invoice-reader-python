"""Document processing: extract raw text (digital PDF, OCR fallback, image OCR).

Also prepares a rasterized page image for the vision model when possible.
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass

from src.core.config import settings
from src.core.exceptions import DocumentProcessingError, UnsupportedFileTypeError
from src.core.logging import get_logger
from src.services.ocr_service import OCRService

logger = get_logger(__name__)

_IMAGE_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "tif": "image/tiff",
    "tiff": "image/tiff",
}


@dataclass
class ProcessedDocument:
    raw_text: str
    source: str  # "pdf_text" | "pdf_ocr" | "image_ocr"
    page_count: int
    # A base64 PNG/JPEG of the first page for the vision model (if available).
    image_b64: str | None = None
    image_media_type: str | None = None


def detect_file_type(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "pdf":
        return "pdf"
    if ext in _IMAGE_TYPES:
        return "image"
    raise UnsupportedFileTypeError(
        f"Unsupported extension: .{ext}",
        details={"supported": ["pdf", *sorted(_IMAGE_TYPES)]},
    )


class DocumentService:
    def __init__(self, ocr: OCRService | None = None) -> None:
        self.ocr = ocr or OCRService()

    def process(self, data: bytes, filename: str) -> ProcessedDocument:
        file_type = detect_file_type(filename)
        if file_type == "pdf":
            return self._process_pdf(data)
        return self._process_image(data, filename)

    def _process_pdf(self, data: bytes) -> ProcessedDocument:
        text, page_count = self._extract_pdf_text(data)
        image_b64, media = self._render_first_page(data)

        if len(text) >= settings.pdf_text_min_chars:
            return ProcessedDocument(
                raw_text=text,
                source="pdf_text",
                page_count=page_count,
                image_b64=image_b64,
                image_media_type=media,
            )
        # Sparse text -> scanned PDF; fall back to OCR.
        logger.info("Digital PDF text sparse (%d chars); using OCR", len(text))
        ocr_text = self.ocr.pdf_to_text(data)
        return ProcessedDocument(
            raw_text=ocr_text or text,
            source="pdf_ocr",
            page_count=page_count,
            image_b64=image_b64,
            image_media_type=media,
        )

    @staticmethod
    def _extract_pdf_text(data: bytes) -> tuple[str, int]:
        try:
            import pdfplumber
        except ImportError as exc:  # pragma: no cover
            raise DocumentProcessingError("pdfplumber is not installed.") from exc
        parts: list[str] = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            page_count = len(pdf.pages)
            for page in pdf.pages:
                parts.append((page.extract_text() or "").strip())
        return "\n\n".join(p for p in parts if p).strip(), page_count

    @staticmethod
    def _render_first_page(data: bytes) -> tuple[str | None, str | None]:
        try:
            from pdf2image import convert_from_bytes
        except ImportError:  # pragma: no cover
            return None, None
        try:
            images = convert_from_bytes(data, dpi=settings.ocr_dpi, first_page=1, last_page=1)
        except Exception:  # noqa: BLE001 - poppler may be unavailable
            return None, None
        if not images:
            return None, None
        buffer = io.BytesIO()
        images[0].save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("ascii"), "image/png"

    def _process_image(self, data: bytes, filename: str) -> ProcessedDocument:
        ext = filename.rsplit(".", 1)[-1].lower()
        media = _IMAGE_TYPES.get(ext, "image/png")
        text = self.ocr.image_to_text(data)
        return ProcessedDocument(
            raw_text=text,
            source="image_ocr",
            page_count=1,
            image_b64=base64.b64encode(data).decode("ascii"),
            image_media_type=media,
        )

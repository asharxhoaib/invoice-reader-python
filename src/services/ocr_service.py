"""Tesseract OCR wrapper (pytesseract), with lazy imports."""

from __future__ import annotations

import io

from src.core.config import settings
from src.core.exceptions import DocumentProcessingError
from src.core.logging import get_logger

logger = get_logger(__name__)


class OCRService:
    """Runs Tesseract OCR over image bytes."""

    def __init__(self, language: str | None = None) -> None:
        self.language = language or settings.ocr_language

    def _configure(self):
        try:
            import pytesseract
        except ImportError as exc:  # pragma: no cover
            raise DocumentProcessingError("pytesseract is not installed.") from exc
        if settings.tesseract_cmd and settings.tesseract_cmd != "tesseract":
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        return pytesseract

    def image_to_text(self, image_bytes: bytes) -> str:
        pytesseract = self._configure()
        try:
            from PIL import Image
        except ImportError as exc:  # pragma: no cover
            raise DocumentProcessingError("Pillow is not installed.") from exc
        try:
            image = Image.open(io.BytesIO(image_bytes))
            return pytesseract.image_to_string(image, lang=self.language).strip()
        except Exception as exc:  # noqa: BLE001
            logger.exception("OCR failed")
            raise DocumentProcessingError(f"OCR failed: {exc}") from exc

    def pdf_to_text(self, pdf_bytes: bytes) -> str:
        """Rasterize a PDF (pdf2image) and OCR every page."""

        try:
            from pdf2image import convert_from_bytes
        except ImportError as exc:  # pragma: no cover
            raise DocumentProcessingError("pdf2image is not installed.") from exc
        try:
            images = convert_from_bytes(pdf_bytes, dpi=settings.ocr_dpi)
        except Exception as exc:  # noqa: BLE001
            raise DocumentProcessingError(f"Could not rasterize PDF: {exc}") from exc

        pytesseract = self._configure()
        pages = []
        for image in images:
            pages.append(pytesseract.image_to_string(image, lang=self.language).strip())
        return "\n\n".join(p for p in pages if p)

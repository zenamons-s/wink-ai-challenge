# -*- coding: utf-8 -*-
"""
Универсальный ридер файлов сценариев:
- DOCX → текст
- TXT  → текст
- PDF  → текст через PyMuPDF (fitz)
"""
from typing import Optional
from io import BytesIO
import os

from docx import Document

# PyMuPDF для чтения PDF
try:
    import fitz  # PyMuPDF
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


def docx_to_text(data: bytes) -> str:
    buf = BytesIO(data)
    doc = Document(buf)
    lines = []
    for p in doc.paragraphs:
        t = (p.text or "").strip()
        if t:
            lines.append(t)
    return "\n".join(lines)


def txt_to_text(data: bytes) -> str:
    # пробуем в UTF-8; при неудаче — cp1251; дальше — latin1, чтобы не падать
    for enc in ("utf-8", "cp1251", "latin1"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", errors="ignore")


def pdf_to_text(data: bytes) -> str:
    """Чтение PDF через PyMuPDF."""
    if not PDF_AVAILABLE:
        return ""
    
    try:
        doc = fitz.open(stream=data, filetype="pdf")
        lines = []
        for page in doc:
            text = page.get_text()
            if text:
                lines.append(text.strip())
        doc.close()
        return "\n".join(lines)
    except Exception as e:
        # В случае ошибки возвращаем пустую строку
        return ""


def sniff_ext(filename: Optional[str]) -> str:
    if not filename:
        return ""
    return os.path.splitext(filename)[1].lower()


def read_file(filename: Optional[str], content: bytes) -> str:
    """
    Определяет тип и конвертирует в обычный текст.
    """
    ext = sniff_ext(filename)
    if ext in (".docx",):
        return docx_to_text(content)
    if ext in (".txt",):
        return txt_to_text(content)
    if ext in (".pdf",):
        return pdf_to_text(content)
    # неизвестное — пробуем как текст
    return txt_to_text(content)

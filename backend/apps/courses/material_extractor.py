import logging
import os

from docx import Document
from pypdf import PdfReader

logger = logging.getLogger(__name__)

MAX_EXTRACTED_CHARS = 30000


def extract_text_from_file(uploaded_file) -> str:
    """Extract plain text from PDF, DOCX, or TXT files for LLM grounding."""
    if not uploaded_file:
        return ""
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    try:
        uploaded_file.seek(0)
        if ext == ".txt":
            raw = uploaded_file.read()
            text = raw.decode("utf-8", errors="ignore")
        elif ext == ".pdf":
            reader = PdfReader(uploaded_file)
            pages = [page.extract_text() or "" for page in reader.pages[:40]]
            text = "\n\n".join(pages)
        elif ext == ".docx":
            doc = Document(uploaded_file)
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        else:
            text = ""
        uploaded_file.seek(0)
        cleaned = " ".join(text.split())
        return cleaned[:MAX_EXTRACTED_CHARS]
    except Exception as exc:
        logger.warning("Failed to extract text from %s: %s", getattr(uploaded_file, "name", "file"), exc)
        return ""

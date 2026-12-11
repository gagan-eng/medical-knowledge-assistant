from pathlib import Path
from pypdf import PdfReader


def parse_pdf(file_path: str | Path) -> list[dict]:
    reader = PdfReader(str(file_path))
    pages: list[dict] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append({"page": idx, "text": text})
    return pages

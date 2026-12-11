import re
from typing import Optional


def chunk_text(text: str, target_tokens: int = 480, overlap_tokens: int = 64) -> list[str]:
    words_per_chunk = max(280, int(target_tokens / 1.3))
    overlap_words = max(30, int(overlap_tokens / 1.3))
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    words = cleaned.split(" ")
    if len(words) <= words_per_chunk:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(len(words), start + words_per_chunk)
        chunk_str = " ".join(words[start:end])
        if end < len(words):
            last_period = max(chunk_str.rfind(". "), chunk_str.rfind("? "), chunk_str.rfind("! "))
            if last_period > int(len(chunk_str) * 0.6):
                chunk_str = chunk_str[: last_period + 1].strip()
                end = start + max(1, len(chunk_str.split(" ")))
        chunks.append(chunk_str)
        if end >= len(words):
            break
        start = max(start + 1, end - overlap_words)
    return chunks


def build_document_chunks(
    doc_id: str,
    title: str,
    source_type: str,
    pages: list[dict],
    url: Optional[str] = None,
) -> list[dict]:
    records: list[dict] = []
    seq = 0
    for item in pages:
        page_num = item.get("page")
        for piece in chunk_text(item.get("text", "")):
            seq += 1
            records.append(
                {
                    "chunk_id": f"{doc_id}_c{seq:03d}",
                    "doc_id": doc_id,
                    "title": title,
                    "source_type": source_type,
                    "page": page_num,
                    "url": url,
                    "text": piece,
                }
            )
    return records

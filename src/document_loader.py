"""
document_loader.py
-------------------
Loads support documents (.md, .txt, .pdf) from the knowledge base directory,
splits them into semantically meaningful chunks (by "## Section:" headers
for md/txt, by paragraph for PDFs), and attaches metadata (source document,
section/page) to every chunk.
"""

import os
import re
from dataclasses import dataclass, field
from typing import List

from pypdf import PdfReader


@dataclass
class Chunk:
    text: str
    source: str          # file name
    section: str         # section/heading name or "Page N"
    chunk_id: str = field(default="")

    def __post_init__(self):
        if not self.chunk_id:
            self.chunk_id = f"{self.source}::{self.section}"


def _split_markdown_or_txt(raw_text: str) -> List[tuple]:
    """
    Splits content on lines that look like section headers:
      '## Section: X'  (markdown)
      'Section: X'     (plain txt)
    Returns list of (section_title, body_text).
    """
    pattern = re.compile(r"^(?:#+\s*)?Section:\s*(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(raw_text))

    if not matches:
        # No explicit sections found -> treat whole doc as one chunk
        return [("Full Document", raw_text.strip())]

    sections = []
    for i, m in enumerate(matches):
        title = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw_text)
        body = raw_text[start:end].strip()
        sections.append((title, body))
    return sections


def _load_pdf(path: str) -> List[Chunk]:
    chunks = []
    reader = PdfReader(path)
    fname = os.path.basename(path)
    for page_num, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = text.strip()
        if not text:
            continue
        # Further split PDF page text on "Section:" markers if present
        sub_sections = _split_markdown_or_txt(text)
        for title, body in sub_sections:
            if not body.strip():
                continue
            chunks.append(Chunk(
                text=f"{title}\n{body}",
                source=fname,
                section=f"Page {page_num} - {title}",
            ))
    return chunks


def _load_text_like(path: str) -> List[Chunk]:
    fname = os.path.basename(path)
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    sections = _split_markdown_or_txt(raw)
    chunks = []
    for title, body in sections:
        if not body.strip():
            continue
        chunks.append(Chunk(text=f"{title}\n{body}", source=fname, section=title))
    return chunks


def load_knowledge_base(data_dir: str) -> List[Chunk]:
    """Loads every supported file under data_dir and returns a flat list of Chunks."""
    all_chunks: List[Chunk] = []
    for fname in sorted(os.listdir(data_dir)):
        path = os.path.join(data_dir, fname)
        if not os.path.isfile(path):
            continue
        ext = fname.lower().rsplit(".", 1)[-1]
        if ext == "pdf":
            all_chunks.extend(_load_pdf(path))
        elif ext in ("md", "txt", "markdown"):
            all_chunks.extend(_load_text_like(path))
        # docx support could be added with python-docx if needed
    return all_chunks


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    kb_chunks = load_knowledge_base(os.path.join(here, "data"))
    print(f"Loaded {len(kb_chunks)} chunks from knowledge base.")
    for c in kb_chunks[:5]:
        print(f"- [{c.source} | {c.section}] {c.text[:80]}...")

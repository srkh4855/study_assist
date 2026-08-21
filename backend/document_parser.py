import uuid
import re
from pathlib import Path
from typing import List, Dict, Any
from pypdf import PdfReader
import docx
from pptx import Presentation
from .config import config

class DocumentChunk:
    def __init__(self, chunk_id: int, doc_id: str, doc_name: str, text: str, page_or_slide: int = None):
        self.chunk_id = chunk_id
        self.doc_id = doc_id
        self.doc_name = doc_name
        self.text = text.strip()
        self.page_or_slide = page_or_slide
        self.char_count = len(self.text)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "doc_name": self.doc_name,
            "text": self.text,
            "page_or_slide": self.page_or_slide,
            "char_count": self.char_count
        }

class DocumentParser:
    @staticmethod
    def extract_text_from_pdf(file_path: Path) -> List[Dict[str, Any]]:
        sections = []
        reader = PdfReader(str(file_path))
        for idx, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if text.strip():
                sections.append({"text": text.strip(), "page": idx + 1})
        return sections

    @staticmethod
    def extract_text_from_docx(file_path: Path) -> List[Dict[str, Any]]:
        doc = docx.Document(str(file_path))
        sections = []
        full_paragraphs = []
        for p in doc.paragraphs:
            if p.text.strip():
                full_paragraphs.append(p.text.strip())
        
        # Also extract table text
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    full_paragraphs.append(row_text)

        text_blob = "\n\n".join(full_paragraphs)
        if text_blob:
            sections.append({"text": text_blob, "page": 1})
        return sections

    @staticmethod
    def extract_text_from_pptx(file_path: Path) -> List[Dict[str, Any]]:
        prs = Presentation(str(file_path))
        sections = []
        for idx, slide in enumerate(prs.slides):
            slide_texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    slide_texts.append(shape.text.strip())
            if slide_texts:
                sections.append({
                    "text": "\n".join(slide_texts),
                    "page": idx + 1
                })
        return sections

    @staticmethod
    def extract_text_from_txt(file_path: Path) -> List[Dict[str, Any]]:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return [{"text": content, "page": 1}] if content.strip() else []

    @classmethod
    def chunk_text(cls, text: str, chunk_size: int = None, chunk_overlap: int = None) -> List[str]:
        chunk_size = chunk_size or config.CHUNK_SIZE
        chunk_overlap = chunk_overlap or config.CHUNK_OVERLAP

        # Normalize whitespace
        text = re.sub(r'\r\n', '\n', text)
        
        # Paragraph-based splitting first
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        
        chunks = []
        current_chunk = ""

        for para in paragraphs:
            if len(current_chunk) + len(para) + 2 <= chunk_size:
                current_chunk = f"{current_chunk}\n\n{para}".strip()
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                
                # If paragraph itself is larger than chunk size, split by sentences
                if len(para) > chunk_size:
                    sentences = re.split(r'(?<=[.?!])\s+', para)
                    sub_chunk = ""
                    for sentence in sentences:
                        if len(sub_chunk) + len(sentence) + 1 <= chunk_size:
                            sub_chunk = f"{sub_chunk} {sentence}".strip()
                        else:
                            if sub_chunk:
                                chunks.append(sub_chunk)
                            sub_chunk = sentence
                    current_chunk = sub_chunk
                else:
                    current_chunk = para

        if current_chunk:
            chunks.append(current_chunk)

        # Fallback if no clean paragraphs
        if not chunks and text.strip():
            for i in range(0, len(text), chunk_size - chunk_overlap):
                chunk = text[i:i + chunk_size].strip()
                if chunk:
                    chunks.append(chunk)

        return chunks

    @classmethod
    def process_file(cls, file_path: Path, original_filename: str) -> Dict[str, Any]:
        ext = file_path.suffix.lower()
        doc_id = f"doc_{uuid.uuid4().hex[:8]}"

        if ext == ".pdf":
            sections = cls.extract_text_from_pdf(file_path)
            file_type = "pdf"
        elif ext in [".docx", ".doc"]:
            sections = cls.extract_text_from_docx(file_path)
            file_type = "docx"
        elif ext in [".pptx", ".ppt"]:
            sections = cls.extract_text_from_pptx(file_path)
            file_type = "pptx"
        else:
            sections = cls.extract_text_from_txt(file_path)
            file_type = "txt"

        chunks: List[DocumentChunk] = []
        chunk_counter = 1
        full_text_parts = []

        for section in sections:
            sec_text = section["text"]
            sec_page = section.get("page")
            full_text_parts.append(sec_text)

            raw_chunks = cls.chunk_text(sec_text)
            for raw_c in raw_chunks:
                if raw_c.strip():
                    chunk_obj = DocumentChunk(
                        chunk_id=chunk_counter,
                        doc_id=doc_id,
                        doc_name=original_filename,
                        text=raw_c,
                        page_or_slide=sec_page
                    )
                    chunks.append(chunk_obj)
                    chunk_counter += 1

        full_text = "\n\n".join(full_text_parts)

        return {
            "id": doc_id,
            "filename": original_filename,
            "file_type": file_type,
            "num_chunks": len(chunks),
            "chunks": [c.to_dict() for c in chunks],
            "full_text": full_text,
            "char_count": len(full_text)
        }

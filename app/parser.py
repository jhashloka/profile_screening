"""
parser.py
---------
Step 1 of the pipeline: turn an uploaded resume file (PDF, DOCX, or TXT)
into a single plain-text string.

This module ONLY deals with text extraction. Skill/education/experience
extraction happens later in extractor.py.

Main entry point:
    extract_resume_text(filepath: str) -> str
"""

from pathlib import Path

import docx  # python-docx
import fitz  # PyMuPDF


def extract_text_from_pdf(filepath: str) -> str:
    """
    Extract all text from a PDF resume using PyMuPDF.

    Input:
        filepath: path to a .pdf file

    Output:
        str - concatenated text of every page, separated by newlines
    """
    text_parts = []
    with fitz.open(filepath) as pdf:
        for page in pdf:
            text_parts.append(page.get_text())
    return "\n".join(text_parts)


def extract_text_from_docx(filepath: str) -> str:
    """
    Extract all text from a DOCX resume using python-docx.

    Reads both normal paragraphs AND any tables (some resumes put
    skills / contact info inside tables).

    Input:
        filepath: path to a .docx file

    Output:
        str - concatenated text, one paragraph/cell per line
    """
    document = docx.Document(filepath)
    lines = []

    for para in document.paragraphs:
        if para.text.strip():
            lines.append(para.text)

    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    lines.append(cell.text)

    return "\n".join(lines)


def extract_text_from_txt(filepath: str) -> str:
    """
    Read a plain-text resume.

    Input:
        filepath: path to a .txt file

    Output:
        str - raw file content
    """
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def extract_resume_text(filepath: str) -> str:
    """
    Dispatcher: detects the file type from its extension and calls the
    matching extractor.

    Input:
        filepath: path to a .pdf, .docx, or .txt resume

    Output:
        str - extracted plain text

    Raises:
        ValueError - if the file extension is not supported
    """
    ext = Path(filepath).suffix.lower()

    if ext == ".pdf":
        return extract_text_from_pdf(filepath)
    if ext == ".docx":
        return extract_text_from_docx(filepath)
    if ext == ".txt":
        return extract_text_from_txt(filepath)

    raise ValueError(
        f"Unsupported file type '{ext}'. Supported types: .pdf, .docx, .txt"
    )
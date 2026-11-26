import io
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

try:
    import chardet
except ImportError:
    chardet = None

import pandas as pd
from docx import Document as DocxDocument
from pypdf import PdfReader


def _detect_encoding(file_bytes: bytes) -> str:
    """Detects text encoding using chardet if installed, otherwise tests common encodings."""
    if chardet is not None:
        detected = chardet.detect(file_bytes)
        if detected and detected.get("encoding"):
            return str(detected["encoding"])
    for enc in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            file_bytes.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "utf-8"


@dataclass
class LoadedDocument:
    """Represents raw content extracted from an uploaded file."""
    filename: str
    file_ext: str
    raw_text: str
    is_tabular: bool = False
    rows: List[Dict[str, Any]] = field(default_factory=list)
    page_count: int = 1
    warnings: List[str] = field(default_factory=list)


def _extract_pdf(file_bytes: bytes) -> tuple[str, int, List[str]]:
    """Extracts text from a PDF file using pypdf."""
    warnings: List[str] = []
    reader = PdfReader(io.BytesIO(file_bytes))
    pages_text: List[str] = []
    for idx, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
            if text.strip():
                pages_text.append(f"[Page {idx + 1}]\n{text}")
        except Exception as exc:
            warnings.append(f"Could not extract page {idx + 1}: {exc}")
    if not pages_text:
        warnings.append("No extractable text found in PDF (it may be scanned/image-based).")
    return "\n\n".join(pages_text), len(reader.pages), warnings


def _extract_docx(file_bytes: bytes) -> tuple[str, List[str]]:
    """Extracts paragraphs and table text from a DOCX file."""
    warnings: List[str] = []
    doc = DocxDocument(io.BytesIO(file_bytes))
    parts: List[str] = []

    for para in doc.paragraphs:
        if para.text and para.text.strip():
            parts.append(para.text.strip())

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            if any(row_cells):
                parts.append(" | ".join(row_cells))

    if not parts:
        warnings.append("No readable text or table rows found in DOCX.")
    return "\n".join(parts), warnings


def _extract_txt(file_bytes: bytes) -> tuple[str, List[str]]:
    """Extracts text from TXT with automatic encoding detection."""
    warnings: List[str] = []
    encoding = _detect_encoding(file_bytes)
    try:
        text = file_bytes.decode(encoding, errors="replace")
    except Exception:
        text = file_bytes.decode("utf-8", errors="replace")
        warnings.append("Fallback UTF-8 decoding used.")
    return text, warnings


def _dataframe_to_records_and_text(df: pd.DataFrame) -> tuple[str, List[Dict[str, Any]], List[str]]:
    """Converts a DataFrame into readable text blocks and structured row dicts."""
    warnings: List[str] = []
    if df.empty:
        return "", [], ["Spreadsheet/CSV contains no rows."]

    # Clean column names
    df = df.dropna(how="all").copy()
    df.columns = [str(col).strip() for col in df.columns]

    rows: List[Dict[str, Any]] = []
    text_blocks: List[str] = []

    for idx, row in df.iterrows():
        row_dict: Dict[str, Any] = {}
        line_parts: List[str] = []
        for col in df.columns:
            val = row[col]
            if pd.notna(val):
                val_str = str(val).strip()
                if val_str and val_str.lower() != "nan":
                    row_dict[col] = val_str
                    line_parts.append(f"{col}: {val_str}")
        if line_parts:
            rows.append(row_dict)
            text_blocks.append(f"Record {len(rows)}:\n" + "\n".join(line_parts))

    return "\n\n---\n\n".join(text_blocks), rows, warnings


def _extract_csv(file_bytes: bytes) -> tuple[str, List[Dict[str, Any]], List[str]]:
    """Extracts tabular records from a CSV file."""
    encoding = _detect_encoding(file_bytes)
    try:
        df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
    except Exception:
        df = pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8", encoding_errors="replace")
    return _dataframe_to_records_and_text(df)


def _extract_xlsx(file_bytes: bytes, file_ext: str) -> tuple[str, List[Dict[str, Any]], List[str]]:
    """Extracts tabular records across all sheets in an Excel workbook."""
    warnings: List[str] = []
    engine = "openpyxl" if file_ext == ".xlsx" else "xlrd"
    excel = pd.ExcelFile(io.BytesIO(file_bytes), engine=engine)

    all_rows: List[Dict[str, Any]] = []
    sheet_texts: List[str] = []

    for sheet_name in excel.sheet_names:
        df = excel.parse(sheet_name)
        text, rows, sheet_warnings = _dataframe_to_records_and_text(df)
        warnings.extend(sheet_warnings)
        if text:
            sheet_texts.append(f"[Sheet: {sheet_name}]\n{text}")
        for r in rows:
            r["_sheet_name"] = sheet_name
            all_rows.append(r)

    return "\n\n".join(sheet_texts), all_rows, warnings


def load_document(filename: str, file_bytes: bytes) -> LoadedDocument:
    """
    Loads an uploaded file (PDF, DOCX, TXT, CSV, XLSX) and returns a LoadedDocument.
    """
    _, ext = os.path.splitext(filename.lower())

    if ext == ".pdf":
        text, page_count, warnings = _extract_pdf(file_bytes)
        return LoadedDocument(
            filename=filename,
            file_ext=ext,
            raw_text=text,
            page_count=page_count,
            warnings=warnings,
        )

    if ext == ".docx":
        text, warnings = _extract_docx(file_bytes)
        return LoadedDocument(
            filename=filename,
            file_ext=ext,
            raw_text=text,
            warnings=warnings,
        )

    if ext == ".txt":
        text, warnings = _extract_txt(file_bytes)
        return LoadedDocument(
            filename=filename,
            file_ext=ext,
            raw_text=text,
            warnings=warnings,
        )

    if ext == ".csv":
        text, rows, warnings = _extract_csv(file_bytes)
        return LoadedDocument(
            filename=filename,
            file_ext=ext,
            raw_text=text,
            is_tabular=True,
            rows=rows,
            warnings=warnings,
        )

    if ext in (".xlsx", ".xls"):
        text, rows, warnings = _extract_xlsx(file_bytes, ext)
        return LoadedDocument(
            filename=filename,
            file_ext=ext,
            raw_text=text,
            is_tabular=True,
            rows=rows,
            warnings=warnings,
        )

    raise ValueError(f"Unsupported file format: {ext}")

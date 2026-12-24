import asyncio
import logging
from collections.abc import Iterable
from io import BytesIO
from itertools import islice
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from fastapi import UploadFile
from pypdf import PdfReader

from app.scrapers.text import strip_nul

MAX_FILE_MB = 5
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024
MAX_UNZIPPED_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARACTERS = 50_000
MAX_PDF_PAGES = 100
CHUNK_BYTES = 64 * 1024
PASTE_INSTEAD = "Paste your resume as text instead."
WRONG_FILE_TYPE = f"Upload a PDF or DOCX file. {PASTE_INSTEAD}"
logger = logging.getLogger(__name__)


class ResumeRejected(Exception):
    """The message is shown to the user, so it says what to do next."""


async def read_resume(file: UploadFile | None, text: str | None) -> str:
    if (file is None) == (text is None):
        raise ResumeRejected("Upload a resume file or paste its text, one of the two.")
    if file is not None:
        data = await _read_limited(file)
        text = await asyncio.to_thread(_extract_text, data)
    return _checked_text(text)


async def _read_limited(file: UploadFile) -> bytes:
    data = bytearray()
    while chunk := await file.read(CHUNK_BYTES):
        data.extend(chunk)
        if len(data) > MAX_FILE_BYTES:
            raise ResumeRejected(
                f"The file is over {MAX_FILE_MB} MB. Upload a smaller one. {PASTE_INSTEAD}"
            )
    return bytes(data)


def _extract_text(data: bytes) -> str:
    if data.startswith(b"%PDF-"):
        extract = _pdf_text
    elif data.startswith(b"PK"):
        extract = _docx_text
    else:
        raise ResumeRejected(WRONG_FILE_TYPE)
    try:
        text = extract(data)
    except ResumeRejected:
        raise
    # A damaged file can make either parsing library raise almost any exception type.
    except Exception as error:
        raise ResumeRejected(f"The file could not be read. {PASTE_INSTEAD}") from error
    if not text.strip():
        raise ResumeRejected(f"No text was found. A scanned image has none. {PASTE_INSTEAD}")
    return text


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise ResumeRejected(
            f"The PDF is encrypted. Save a copy without a password. {PASTE_INSTEAD}"
        )
    if len(reader.pages) > MAX_PDF_PAGES:
        logger.warning("Read only %d of %d resume pages", MAX_PDF_PAGES, len(reader.pages))
    pages = islice(reader.pages, MAX_PDF_PAGES)
    return _join_up_to_limit(page.extract_text() for page in pages)


def _docx_text(data: bytes) -> str:
    _check_docx_archive(data)
    document = Document(BytesIO(data))
    # Walking every paragraph element also reaches tables and text boxes.
    elements = document.element.body.iter(qn("w:p"))
    return _join_up_to_limit(Paragraph(element, document).text for element in elements)


def _check_docx_archive(data: bytes) -> None:
    with ZipFile(BytesIO(data)) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ResumeRejected(WRONG_FILE_TYPE)
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNZIPPED_BYTES:
            raise ResumeRejected(f"The DOCX is too large once unpacked. {PASTE_INSTEAD}")


def _join_up_to_limit(parts: Iterable[str]) -> str:
    """Stops reading once the text is certain to be rejected as too long."""
    collected = []
    length = 0
    for part in parts:
        collected.append(part)
        length += len(strip_nul(part).strip())
        if length > MAX_TEXT_CHARACTERS:
            break
    return "\n".join(collected)


def _checked_text(text: str) -> str:
    cleaned = strip_nul(text).strip()
    if not cleaned:
        raise ResumeRejected("The resume text is empty. Paste your resume text.")
    if len(cleaned) > MAX_TEXT_CHARACTERS:
        raise ResumeRejected(
            f"The resume has over {MAX_TEXT_CHARACTERS:,} characters. Paste a shorter version."
        )
    return cleaned

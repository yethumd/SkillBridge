"""File parsing API: POST /api/files/parse."""

import io

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.parsing.parser import ParseError, clean_text, parse_file

client = TestClient(app)


def _upload(name: str, content: bytes, content_type: str = "application/octet-stream"):
    return client.post("/api/files/parse", files={"file": (name, content, content_type)})


def _docx_bytes(*paragraphs: str) -> bytes:
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_txt_parses():
    r = _upload("cv.txt", b"Jane Doe\nPython developer with   5 years of FastAPI.\n\n\n\nSkills: Docker")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["filename"] == "cv.txt"
    assert "Python developer with 5 years of FastAPI." in data["text"]
    assert "\n\n\n" not in data["text"]
    assert data["char_count"] == len(data["text"])
    assert r.json()["meta"]["status"] == "ok"


def test_md_parses():
    r = _upload("cv.md", b"# Jane\nReact and TypeScript engineer, 4 years.")
    assert r.status_code == 200 and "TypeScript" in r.json()["data"]["text"]


def test_docx_parses():
    r = _upload("cv.docx", _docx_bytes("John Smith", "Senior Java engineer with Spring Boot and AWS."))
    assert r.status_code == 200
    assert "Spring Boot and AWS" in r.json()["data"]["text"]


def test_unsupported_extension_is_415():
    r = _upload("photo.png", b"\x89PNG\r\n\x1a\n fake image")
    assert r.status_code == 415
    assert r.json()["detail"] == "Please upload a PDF, DOCX or TXT file."


def test_empty_file_is_422():
    r = _upload("empty.txt", b"")
    assert r.status_code == 422


def test_whitespace_only_file_is_422():
    assert _upload("blank.txt", b"   \n\n  ").status_code == 422


def test_file_over_limit_is_413():
    big = b"a" * (get_settings().max_upload_mb * 1024 * 1024 + 1)
    r = _upload("big.txt", big)
    assert r.status_code == 413
    assert "MB" in r.json()["detail"]


def test_corrupt_docx_is_422_not_500():
    r = _upload("broken.docx", b"this is not a zip file at all")
    assert r.status_code == 422


def test_corrupt_pdf_is_422_not_500():
    r = _upload("broken.pdf", b"%PDF-1.4 garbage without structure")
    assert r.status_code == 422


def test_pdf_without_text_is_422_with_paste_hint():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    r = _upload("scan.pdf", buf.getvalue())
    assert r.status_code == 422
    assert "paste the text" in r.json()["detail"]


def test_extension_is_case_insensitive():
    assert _upload("CV.TXT", b"Data engineer with Spark, Airflow and SQL.").status_code == 200


def test_clean_text_joins_wrapped_lines_and_collapses_space():
    raw = "Built REST APIs for\r\npayments   with  FastAPI.\n\n\n\nSkills\nPython\t\tDocker  "
    assert clean_text(raw) == "Built REST APIs for payments with FastAPI.\n\nSkills\nPython Docker"


def test_clean_text_keeps_bullets_on_their_own_lines():
    raw = "Experience\n- Led a team of 4\n- Shipped the mobile app"
    assert clean_text(raw) == raw


def test_parse_file_raises_parse_error_for_unknown_type():
    with pytest.raises(ParseError) as e:
        parse_file("x.exe", b"MZ")
    assert e.value.status_code == 415


def _text_pdf(text: str) -> bytes:
    """A minimal one-page PDF with a real text layer (built by hand, no extra dependency)."""
    stream = f"BT /F1 12 Tf 20 150 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 200] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def test_pdf_with_text_parses():
    r = _upload("cv.pdf", _text_pdf("Jane Doe, backend engineer with Python, FastAPI, PostgreSQL and Docker"))
    assert r.status_code == 200
    assert "FastAPI, PostgreSQL and Docker" in r.json()["data"]["text"]

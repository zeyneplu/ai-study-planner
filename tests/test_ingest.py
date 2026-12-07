import pytest

from study_planner.ingest import (
    Document,
    EmptyDocumentError,
    UnsupportedFileTypeError,
    extract_text,
    ingest_files,
)


def make_pdf(pages: list[str]) -> bytes:
    """Build a minimal valid PDF with one line of text per page (no extra deps)."""
    n = len(pages)
    font_id = 3 + 2 * n
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode(),
    ]
    for i, text in enumerate(pages):
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode()
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode()
        )
        objects.append(
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"
        )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for num, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{num} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def test_txt_is_decoded():
    assert extract_text("notes.txt", "Week 1: Graphs\n".encode()) == "Week 1: Graphs"


def test_markdown_is_kept_as_text():
    assert extract_text("syllabus.md", b"# CS101\n\n- Sorting\n") == "# CS101\n\n- Sorting"


def test_extension_is_case_insensitive():
    assert extract_text("NOTES.TXT", b"hello") == "hello"


def test_utf8_bom_and_non_utf8_bytes_are_handled():
    assert extract_text("a.txt", b"\xef\xbb\xbfcaf\xc3\xa9") == "café"
    assert extract_text("b.txt", "café".encode("latin-1")) == "café"


def test_windows_line_endings_are_normalised():
    assert extract_text("a.txt", b"one\r\ntwo\r\n") == "one\ntwo"


def test_pdf_text_is_extracted_from_all_pages():
    text = extract_text("syllabus.pdf", make_pdf(["Week 1: Recursion", "Final exam (May 20)"]))
    assert "Week 1: Recursion" in text
    assert "Final exam (May 20)" in text
    assert text.index("Recursion") < text.index("Final exam")


def test_unsupported_extension_is_rejected():
    with pytest.raises(UnsupportedFileTypeError, match=r"\.docx"):
        extract_text("slides.docx", b"whatever")


def test_corrupt_pdf_raises_value_error():
    with pytest.raises(ValueError, match="broken.pdf"):
        extract_text("broken.pdf", b"this is not a pdf")


def test_empty_document_is_rejected():
    with pytest.raises(EmptyDocumentError, match="blank.txt"):
        extract_text("blank.txt", b"  \n\n")


def test_ingest_files_returns_documents_in_order():
    docs = ingest_files([("a.txt", b"alpha"), ("b.pdf", make_pdf(["beta"]))])
    assert docs == [Document(name="a.txt", text="alpha"), Document(name="b.pdf", text="beta")]


def test_any_pdf_library_failure_is_reported_as_an_unreadable_file(monkeypatch):
    import pypdf

    class Broken:
        def __init__(self, *a, **k):
            raise RuntimeError("cryptography>=3.1 is required for AES algorithm")

    monkeypatch.setattr(pypdf, "PdfReader", Broken)
    with pytest.raises(ValueError, match="locked.pdf"):
        extract_text("locked.pdf", b"%PDF-1.7 whatever")

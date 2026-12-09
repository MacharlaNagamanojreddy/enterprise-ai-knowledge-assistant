import pytest

from app.rag.cleaning import clean_text
from app.rag.extraction import ExtractionError, extract_text
from tests.fakes import make_docx, make_pdf


def test_pdf_text_extracted_per_page(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(make_pdf(["Annual leave is 25 days.", "Sick leave is 10 days."]))
    pages = extract_text(path)
    assert [p.page_number for p in pages] == [1, 2]
    assert "25 days" in pages[0].text
    assert "Sick leave" in pages[1].text


def test_docx_paragraphs_and_tables(tmp_path):
    path = tmp_path / "a.docx"
    path.write_bytes(
        make_docx(
            ["Remote work policy.", "Up to 3 days per week."], [["Role", "Days"], ["Engineer", "3"]]
        )
    )
    [page] = extract_text(path)
    assert page.page_number is None
    assert "Remote work policy." in page.text
    assert "Engineer | 3" in page.text


def test_txt_with_bom(tmp_path):
    path = tmp_path / "a.txt"
    path.write_bytes("﻿Hello policy".encode())
    assert extract_text(path)[0].text == "Hello policy"


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("bad.pdf", b"%PDF-1.4 garbage", "corrupted"),
        ("bad.docx", b"PK\x03\x04 not a real zip", "corrupted"),
        ("bad.txt", b"\xff\xfe\xfa invalid", "UTF-8"),
    ],
)
def test_corrupt_files_raise_extraction_error(tmp_path, name, content, message):
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(ExtractionError, match=message):
        extract_text(path)


def test_missing_file(tmp_path):
    with pytest.raises(ExtractionError, match="missing"):
        extract_text(tmp_path / "gone.txt")


def test_clean_text_normalises_pdf_artifacts():
    raw = "The ﬁnal  bene-\nfits\r\npolicy\twraps here.\n\n\n\nNew\x00 paragraph.  "
    assert clean_text(raw) == "The final benefits policy wraps here.\n\nNew paragraph."


def test_clean_text_empty():
    assert clean_text("  \n\n \t ") == ""

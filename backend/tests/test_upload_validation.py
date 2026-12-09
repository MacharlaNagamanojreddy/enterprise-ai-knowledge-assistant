import io

import pytest

from app.services.storage import LocalFileStorage
from app.services.upload_validation import (
    FileTooLargeError,
    InvalidUploadError,
    sanitize_filename,
    validate_upload,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("report.pdf", "report.pdf"),
        ("../../etc/passwd.txt", "passwd.txt"),
        ("C:\\Users\\me\\doc.docx", "doc.docx"),
        ("bad\x00na\nme.txt", "badname.txt"),
        ("  spaced.txt  ", "spaced.txt"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "../", ".."])
def test_sanitize_rejects_empty_names(raw):
    with pytest.raises(InvalidUploadError):
        sanitize_filename(raw)


def test_sanitize_truncates_but_keeps_extension():
    name = sanitize_filename("a" * 300 + ".pdf")
    assert len(name) == 255 and name.endswith(".pdf")


def test_size_limit_enforced_while_streaming():
    with pytest.raises(FileTooLargeError):
        validate_upload("a.txt", io.BytesIO(b"x" * 101), max_bytes=100)
    ok = validate_upload("a.txt", io.BytesIO(b"x" * 100), max_bytes=100)
    assert ok.size_bytes == 100
    ok.file.close()


def test_utf8_character_split_at_sniff_boundary_is_accepted():
    content = b"a" * 8191 + "é".encode()  # 2-byte char straddles the 8192-byte sniff window
    result = validate_upload("a.txt", io.BytesIO(content), max_bytes=10_000)
    assert result.size_bytes == len(content)
    result.file.close()


def test_storage_rejects_keys_outside_base(tmp_path):
    storage = LocalFileStorage(tmp_path)
    with pytest.raises(ValueError):
        storage.path_for("../outside.txt")


def test_storage_save_and_delete(tmp_path):
    storage = LocalFileStorage(tmp_path)
    storage.save("u/1.txt", io.BytesIO(b"data"))
    assert (tmp_path / "u" / "1.txt").read_bytes() == b"data"
    assert not list((tmp_path / "u").glob(".upload-*"))  # temp file renamed away
    storage.delete("u/1.txt")
    storage.delete("u/1.txt")  # deleting twice is fine
    assert not (tmp_path / "u" / "1.txt").exists()

"""Test doubles and fixture-file builders. Never imported by application code."""

import hashlib
import io
import math
import re

from app.models.chunk import EMBEDDING_DIMENSIONS


class FakeEmbeddingProvider:
    """Deterministic bag-of-words hashing embedder.

    Texts that share words get similar vectors, which is enough to test storage now and
    retrieval ranking later, without any network call.
    """

    dimensions = EMBEDDING_DIMENSIONS

    def __init__(self):
        self.calls: list[list[str]] = []
        self.fail_with: Exception | None = None

    def _vector(self, text: str) -> list[float]:
        v = [0.0] * self.dimensions
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            h = int(hashlib.sha256(word.encode()).hexdigest(), 16)
            v[h % self.dimensions] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        if self.fail_with:
            raise self.fail_with
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def make_pdf(pages: list[str]) -> bytes:
    """Build a minimal valid PDF with one line of Helvetica text per page."""
    objects: list[bytes] = []
    n = len(pages)
    font_id = 3 + 2 * n
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode())
    for i, text in enumerate(pages):
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode()
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for num, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{num} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
    return out.getvalue()


def make_docx(paragraphs: list[str], table: list[list[str]] | None = None) -> bytes:
    from docx import Document

    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    if table:
        t = doc.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, value in enumerate(row):
                t.cell(r, c).text = value
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


class FakeLLM:
    """Scripted LLM: `respond(messages) -> str`. Records every call."""

    model = "fake-llm"

    def __init__(self, respond=None):
        from app.rag.llm import LLMResult

        self._result_cls = LLMResult
        self.respond = respond or (lambda messages: "Answer from the sources [1].")
        self.calls: list = []
        self.fail_with: Exception | None = None

    def generate(self, messages):
        self.calls.append(messages)
        if self.fail_with:
            raise self.fail_with
        return self._result_cls(text=self.respond(messages), model=self.model)

    def stream(self, messages):
        """Yield the scripted answer in small chunks, like a real streaming model."""
        self.calls.append(messages)
        if self.fail_with:
            raise self.fail_with
        text = self.respond(messages)
        for i in range(0, len(text), 4):
            yield text[i : i + 4]

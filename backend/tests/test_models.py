import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    Conversation,
    Document,
    DocumentChunk,
    DocumentStatus,
    KnowledgeBase,
    Message,
    MessageRole,
    User,
)
from app.models.chunk import EMBEDDING_DIMENSIONS


def _user(db, email="owner@example.com") -> User:
    u = User(email=email, full_name="Owner", hashed_password="x")
    db.add(u)
    db.flush()
    return u


def _kb_with_document(db, user, name="Policies"):
    kb = KnowledgeBase(owner_id=user.id, name=name)
    db.add(kb)
    db.flush()
    doc = Document(
        knowledge_base_id=kb.id,
        owner_id=user.id,
        filename="handbook.pdf",
        content_type="application/pdf",
        size_bytes=1024,
        storage_path="x/handbook.pdf",
    )
    db.add(doc)
    db.flush()
    chunk = DocumentChunk(
        document_id=doc.id,
        knowledge_base_id=kb.id,
        owner_id=user.id,
        chunk_index=0,
        content="Employees get 25 days of leave.",
        token_count=7,
        embedding=[0.1] * EMBEDDING_DIMENSIONS,
        chunk_metadata={"page": 3},
    )
    db.add(chunk)
    db.commit()
    return kb, doc, chunk


def test_document_defaults(db):
    _, doc, _ = _kb_with_document(db, _user(db))
    db.refresh(doc)
    assert doc.status is DocumentStatus.PENDING
    assert doc.chunk_count == 0
    assert doc.created_at is not None


def test_chunk_embedding_and_metadata_roundtrip(db):
    _, _, chunk = _kb_with_document(db, _user(db))
    db.expire_all()
    loaded = db.get(DocumentChunk, chunk.id)
    assert len(loaded.embedding) == EMBEDDING_DIMENSIONS
    assert loaded.embedding[0] == pytest.approx(0.1)
    assert loaded.chunk_metadata == {"page": 3}


def test_kb_name_unique_across_workspace_case_insensitive(db):
    a, b = _user(db, "a@x.com"), _user(db, "b@x.com")
    db.add(KnowledgeBase(owner_id=a.id, name="HR"))
    db.commit()
    db.add(KnowledgeBase(owner_id=b.id, name="hr"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_new_users_default_to_member_role(db):
    from app.core.permissions import Role

    assert _user(db).role is Role.MEMBER


def test_chunk_index_unique_per_document(db):
    user = _user(db)
    kb, doc, _ = _kb_with_document(db, user)
    db.add(
        DocumentChunk(
            document_id=doc.id,
            knowledge_base_id=kb.id,
            owner_id=user.id,
            chunk_index=0,
            content="dup",
            token_count=1,
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_deleting_kb_cascades_to_documents_and_chunks_but_keeps_conversations(db):
    user = _user(db)
    kb, _, _ = _kb_with_document(db, user)
    conv = Conversation(owner_id=user.id, knowledge_base_id=kb.id, title="Leave policy")
    db.add(conv)
    db.commit()

    db.delete(kb)
    db.commit()
    db.expire_all()

    assert db.scalar(select(func.count()).select_from(Document)) == 0
    assert db.scalar(select(func.count()).select_from(DocumentChunk)) == 0
    assert db.get(Conversation, conv.id).knowledge_base_id is None


def test_deleting_user_removes_all_owned_data(db):
    user = _user(db)
    _kb_with_document(db, user)
    conv = Conversation(owner_id=user.id, title="Chat")
    conv.messages.append(Message(role=MessageRole.USER, content="hi"))
    db.add(conv)
    db.commit()

    db.delete(user)
    db.commit()

    for model in (KnowledgeBase, Document, DocumentChunk, Conversation, Message):
        assert db.scalar(select(func.count()).select_from(model)) == 0, model.__name__


def test_message_citations_stored_as_json(db):
    user = _user(db)
    conv = Conversation(owner_id=user.id, title="Q")
    conv.messages.append(
        Message(
            role=MessageRole.ASSISTANT,
            content="25 days.",
            citations=[{"document": "handbook.pdf", "chunk_index": 0, "excerpt": "25 days"}],
        )
    )
    db.add(conv)
    db.commit()
    db.expire_all()
    msg = db.scalar(select(Message))
    assert msg.role is MessageRole.ASSISTANT
    assert msg.citations[0]["document"] == "handbook.pdf"

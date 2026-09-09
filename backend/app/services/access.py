"""
Document access rules.

There is exactly one rule in the product, and it lives here:

    You may READ a document if you uploaded it, or if it has been shared into
    a workspace you belong to.
    You may EDIT or DELETE a document only if you uploaded it.

Every read path — chat, quizzes, learning plans, the Telegram bot — composes
`readable_documents()` into its query, so sharing a document into a workspace
lights it up across the whole product at once and nothing can drift out of sync.
"""

from typing import Optional

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session

from ..models.document import Document
from ..models.workspace import WorkspaceMember


def workspace_ids_for(user_id: int):
    """Subquery of the workspace ids this user belongs to."""
    return select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user_id)


def readable_documents(user_id: int) -> ColumnElement[bool]:
    """
    SQL filter for every document `user_id` is allowed to read.

    Compose it into any query over Document:

        db.query(Document).filter(readable_documents(user_id))
    """
    return or_(
        Document.user_id == user_id,
        Document.workspace_id.in_(workspace_ids_for(user_id)),
    )


def get_readable_document(db: Session, document_id: int, user_id: int) -> Optional[Document]:
    """The document if the user may read it, otherwise None."""
    return (
        db.query(Document).filter(Document.id == document_id, readable_documents(user_id)).first()
    )


def get_owned_document(db: Session, document_id: int, user_id: int) -> Optional[Document]:
    """The document if the user uploaded it, otherwise None. Use before mutating."""
    return (
        db.query(Document).filter(Document.id == document_id, Document.user_id == user_id).first()
    )


def readable_document_ids(db: Session, user_id: int) -> list[int]:
    """Ids of every document the user may read. Prefer `readable_documents()`
    where the caller can filter in SQL rather than materialising the list."""
    return [row[0] for row in db.query(Document.id).filter(readable_documents(user_id)).all()]

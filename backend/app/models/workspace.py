"""
Workspace models — shared study and research groups.

A workspace is a group of people working on the same thing: a course, a lab, a
thesis, a project. It owns a shared pile of documents, and every member can
chat with the AI over those documents, quiz themselves on them, and build
learning plans from them exactly as they would with their own uploads.

Membership is the access boundary. A document shared into a workspace becomes
readable by every member; the uploader stays its owner and is the only one who
can edit or delete it.
"""

import secrets
import string
import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import (
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base

if TYPE_CHECKING:
    from .document import Document
    from .user import User

# Unambiguous alphabet: no O/0, I/1 — these codes get read aloud and retyped.
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_join_code(length: int = 8) -> str:
    """A short, human-transcribable code for joining a workspace."""
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


class WorkspaceRole(str, Enum):
    """What a member may do inside a workspace."""

    OWNER = "owner"  # everything, including deleting the workspace
    ADMIN = "admin"  # manage members and settings
    MEMBER = "member"  # read shared material, share their own, participate


class WorkspaceVisibility(str, Enum):
    """Who can find a workspace."""

    PRIVATE = "private"  # invite code only
    PUBLIC = "public"  # listed in Discover; anyone signed in may join


class Workspace(Base):
    """A shared study or research group."""

    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    uuid: Mapped[str] = mapped_column(
        String(36),
        default=lambda: str(uuid.uuid4()),
        unique=True,
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Free-text field of study, e.g. "Molecular Biology", "Uzbek Literature".
    # Powers Discover browsing without imposing a fixed taxonomy on the world.
    subject: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)

    visibility: Mapped[WorkspaceVisibility] = mapped_column(
        SQLEnum(WorkspaceVisibility),
        default=WorkspaceVisibility.PRIVATE,
        nullable=False,
        index=True,
    )

    # Rotatable code that lets someone join without an email invite — the only
    # thing you need to bring a study group in from a group chat.
    join_code: Mapped[str] = mapped_column(
        String(16), default=generate_join_code, unique=True, nullable=False, index=True
    )
    join_code_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    created_by: Mapped["User"] = relationship("User", foreign_keys=[created_by_id])
    members: Mapped[list["WorkspaceMember"]] = relationship(
        "WorkspaceMember",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    documents: Mapped[list["Document"]] = relationship("Document", back_populates="workspace")

    def __repr__(self) -> str:
        return f"<Workspace(id={self.id}, name={self.name!r})>"


class WorkspaceMember(Base):
    """A person's membership of a workspace."""

    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[WorkspaceRole] = mapped_column(
        SQLEnum(WorkspaceRole), default=WorkspaceRole.MEMBER, nullable=False
    )

    joined_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    workspace: Mapped["Workspace"] = relationship("Workspace", back_populates="members")
    user: Mapped["User"] = relationship("User", back_populates="workspace_memberships")

    def __repr__(self) -> str:
        return f"<WorkspaceMember(workspace_id={self.workspace_id}, user_id={self.user_id}, role={self.role})>"

    @property
    def can_manage(self) -> bool:
        """Owners and admins may manage members and workspace settings."""
        return self.role in (WorkspaceRole.OWNER, WorkspaceRole.ADMIN)


class WorkspacePost(Base):
    """A mini-group, a message inside one, or an Ilm AI reply.

    - kind "topic" with no parent is a mini-group.
    - A message has a mini-group as its parent. One that calls the AI has
      `asks_ai` set; a message with `asks_ai` and no parent was asked from
      the shared AI panel rather than inside a mini-group.
    - An AI reply (kind "ai" or "ai_error") sits beside the message it answers
      and points at it through `reply_to_id`, so every answer belongs to
      exactly one question however many people ask at once.
    - A member's message can also reply to another message in the same
      mini-group through `reply_to_id`; it is quoted above the reply.
    - A message can carry one file through `document_id`. The file is an
      ordinary document shared into the workspace, so the usual access rule
      decides who may open it.
    """

    __tablename__ = "workspace_posts"
    __table_args__ = (Index("ix_workspace_posts_feed", "workspace_id", "parent_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("workspace_posts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    reply_to_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("workspace_posts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    document_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="question")
    body: Mapped[str] = mapped_column(Text, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    asks_ai: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    author: Mapped["User"] = relationship("User")
    document: Mapped[Optional["Document"]] = relationship("Document")
    reply_to: Mapped[Optional["WorkspacePost"]] = relationship(
        "WorkspacePost", remote_side="WorkspacePost.id", foreign_keys=[reply_to_id]
    )

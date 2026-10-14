"""
Workspace service — creating groups, managing membership, sharing material.

Every function that touches a workspace takes the acting user and checks their
membership first, so authorisation lives here rather than being re-derived in
each route.
"""

import logging
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models.document import Document
from ..models.user import User
from ..models.workspace import (
    Workspace,
    WorkspaceMember,
    WorkspacePost,
    WorkspaceRole,
    WorkspaceVisibility,
    generate_join_code,
)

logger = logging.getLogger(__name__)

MAX_WORKSPACES_PER_USER = 50


class WorkspaceService:
    def __init__(self, db: Session):
        self.db = db

    # --- lookups -------------------------------------------------------

    def get_membership(self, workspace_id: int, user_id: int) -> Optional[WorkspaceMember]:
        return (
            self.db.query(WorkspaceMember)
            .filter(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == user_id,
            )
            .first()
        )

    def require_member(self, workspace_id: int, user_id: int) -> WorkspaceMember:
        """The user's membership, or 404.

        Non-members get 404 rather than 403 so a private workspace's existence
        is not disclosed by probing ids.
        """
        membership = self.get_membership(workspace_id, user_id)
        if membership is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
        return membership

    def require_manager(self, workspace_id: int, user_id: int) -> WorkspaceMember:
        """Membership with owner/admin rights, or 403."""
        membership = self.require_member(workspace_id, user_id)
        if not membership.can_manage:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only workspace owners and admins can do this",
            )
        return membership

    def require_owner(self, workspace_id: int, user_id: int) -> WorkspaceMember:
        membership = self.require_member(workspace_id, user_id)
        if membership.role != WorkspaceRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the workspace owner can do this",
            )
        return membership

    def get_workspace(self, workspace_id: int) -> Workspace:
        workspace = self.db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
        return workspace

    def list_for_user(self, user_id: int) -> List[Workspace]:
        return (
            self.db.query(Workspace)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .filter(WorkspaceMember.user_id == user_id)
            .order_by(Workspace.updated_at.desc())
            .all()
        )

    def discover(
        self,
        user_id: int,
        subject: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 30,
        offset: int = 0,
    ) -> List[Workspace]:
        """Public workspaces anyone signed in can browse and join."""
        query = self.db.query(Workspace).filter(Workspace.visibility == WorkspaceVisibility.PUBLIC)
        if subject:
            query = query.filter(Workspace.subject.ilike(f"%{subject.strip()}%"))
        if search:
            term = f"%{search.strip()}%"
            query = query.filter(Workspace.name.ilike(term) | Workspace.description.ilike(term))
        return (
            query.order_by(Workspace.created_at.desc(), Workspace.id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    # --- counts (one query each, for list responses) --------------------

    def member_count(self, workspace_id: int) -> int:
        return (
            self.db.query(func.count(WorkspaceMember.id))
            .filter(WorkspaceMember.workspace_id == workspace_id)
            .scalar()
            or 0
        )

    def document_count(self, workspace_id: int) -> int:
        return (
            self.db.query(func.count(Document.id))
            .filter(Document.workspace_id == workspace_id)
            .scalar()
            or 0
        )

    # --- mutations ------------------------------------------------------

    def create(
        self,
        user: User,
        name: str,
        description: Optional[str] = None,
        subject: Optional[str] = None,
        visibility: WorkspaceVisibility = WorkspaceVisibility.PRIVATE,
    ) -> Workspace:
        """Create a workspace with its creator as owner."""
        self._require_membership_capacity(user.id)

        workspace = Workspace(
            name=name.strip(),
            description=(description or "").strip() or None,
            subject=(subject or "").strip() or None,
            visibility=visibility,
            created_by_id=user.id,
            join_code=self._unique_join_code(),
        )
        self.db.add(workspace)
        self.db.flush()  # assign workspace.id

        self.db.add(
            WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=WorkspaceRole.OWNER)
        )
        self.db.commit()
        self.db.refresh(workspace)
        return workspace

    def update(
        self,
        workspace: Workspace,
        name: Optional[str] = None,
        description: Optional[str] = None,
        subject: Optional[str] = None,
        visibility: Optional[WorkspaceVisibility] = None,
        join_code_enabled: Optional[bool] = None,
    ) -> Workspace:
        if name is not None and name.strip():
            workspace.name = name.strip()
        if description is not None:
            workspace.description = description.strip() or None
        if subject is not None:
            workspace.subject = subject.strip() or None
        if visibility is not None:
            workspace.visibility = visibility
        if join_code_enabled is not None:
            workspace.join_code_enabled = join_code_enabled
        self.db.commit()
        self.db.refresh(workspace)
        return workspace

    def rotate_join_code(self, workspace: Workspace) -> Workspace:
        """Issue a new code, invalidating the old one."""
        workspace.join_code = self._unique_join_code()
        self.db.commit()
        self.db.refresh(workspace)
        return workspace

    def delete(self, workspace: Workspace) -> None:
        """Delete a workspace. Shared documents survive and revert to private
        (the FK is ON DELETE SET NULL), so nobody loses their uploads."""
        self.db.query(WorkspacePost).filter(WorkspacePost.workspace_id == workspace.id).delete(
            synchronize_session=False
        )
        self.db.delete(workspace)
        self.db.commit()

    def join_by_code(self, user: User, code: str) -> Workspace:
        workspace = (
            self.db.query(Workspace).filter(Workspace.join_code == code.strip().upper()).first()
        )
        if workspace is None or not workspace.join_code_enabled:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="That join code is not valid. Check it with whoever shared it.",
            )
        return self._add_member(workspace, user)

    def join_public(self, user: User, workspace_id: int) -> Workspace:
        workspace = self.get_workspace(workspace_id)
        if workspace.visibility != WorkspaceVisibility.PUBLIC:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
        return self._add_member(workspace, user)

    def _require_membership_capacity(self, user_id: int) -> None:
        existing = (
            self.db.query(func.count(WorkspaceMember.id))
            .filter(WorkspaceMember.user_id == user_id)
            .scalar()
            or 0
        )
        if existing >= MAX_WORKSPACES_PER_USER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"You can belong to at most {MAX_WORKSPACES_PER_USER} workspaces.",
            )

    def _add_member(self, workspace: Workspace, user: User) -> Workspace:
        if self.get_membership(workspace.id, user.id) is not None:
            return workspace  # already in: joining twice is a no-op, not an error
        self._require_membership_capacity(user.id)
        self.db.add(
            WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=WorkspaceRole.MEMBER)
        )
        try:
            self.db.commit()
        except IntegrityError:
            # A concurrent join for the same user won the unique constraint.
            self.db.rollback()
        self.db.refresh(workspace)
        return workspace

    def list_members(self, workspace_id: int) -> List[WorkspaceMember]:
        return (
            self.db.query(WorkspaceMember)
            .filter(WorkspaceMember.workspace_id == workspace_id)
            .order_by(WorkspaceMember.joined_at)
            .all()
        )

    @staticmethod
    def _require_rank_over(actor: Optional[WorkspaceMember], target: WorkspaceMember) -> None:
        """Admins manage members; only the owner manages other admins."""
        if (
            actor is not None
            and actor.user_id != target.user_id
            and target.role == WorkspaceRole.ADMIN
            and actor.role != WorkspaceRole.OWNER
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the workspace owner can change or remove an admin",
            )

    def set_member_role(
        self,
        workspace_id: int,
        target_user_id: int,
        role: WorkspaceRole,
        *,
        actor: Optional[WorkspaceMember] = None,
    ) -> WorkspaceMember:
        membership = self.get_membership(workspace_id, target_user_id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="That person is not a member"
            )
        self._require_rank_over(actor, membership)
        if membership.role == WorkspaceRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transfer ownership before changing the owner's role.",
            )
        if role == WorkspaceRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Use ownership transfer to make someone the owner.",
            )
        membership.role = role
        self.db.commit()
        self.db.refresh(membership)
        return membership

    def remove_member(
        self,
        workspace_id: int,
        target_user_id: int,
        *,
        actor: Optional[WorkspaceMember] = None,
    ) -> None:
        membership = self.get_membership(workspace_id, target_user_id)
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="That person is not a member"
            )
        self._require_rank_over(actor, membership)
        if membership.role == WorkspaceRole.OWNER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The owner cannot be removed. Transfer ownership or delete the workspace.",
            )
        # Their shared documents go back to being private to them.
        self.db.query(Document).filter(
            Document.workspace_id == workspace_id, Document.user_id == target_user_id
        ).update({Document.workspace_id: None}, synchronize_session=False)
        self.db.delete(membership)
        self.db.commit()

    def transfer_ownership(self, workspace_id: int, new_owner_id: int) -> None:
        current = (
            self.db.query(WorkspaceMember)
            .filter(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.role == WorkspaceRole.OWNER,
            )
            .first()
        )
        incoming = self.get_membership(workspace_id, new_owner_id)
        if incoming is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="That person is not a member"
            )
        if current is not None:
            current.role = WorkspaceRole.ADMIN
        incoming.role = WorkspaceRole.OWNER
        self.db.commit()

    # --- sharing material ------------------------------------------------

    def share_document(self, workspace_id: int, document_id: int, user: User) -> Document:
        """Share one of the user's own documents into a workspace they belong to."""
        self.require_member(workspace_id, user.id)
        document = (
            self.db.query(Document)
            .filter(Document.id == document_id, Document.user_id == user.id)
            .first()
        )
        if document is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found, or you are not its owner.",
            )
        document.workspace_id = workspace_id
        self.db.commit()
        self.db.refresh(document)
        return document

    def unshare_document(self, workspace_id: int, document_id: int, user: User) -> Document:
        """Take a document back out of a workspace.

        The uploader can always unshare their own; managers can unshare anything
        in the workspace they moderate.
        """
        membership = self.require_member(workspace_id, user.id)
        document = (
            self.db.query(Document)
            .filter(Document.id == document_id, Document.workspace_id == workspace_id)
            .first()
        )
        if document is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="That document is not shared in this workspace.",
            )
        if document.user_id != user.id and not membership.can_manage:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the uploader or a workspace admin can remove this.",
            )
        document.workspace_id = None
        self.db.commit()
        self.db.refresh(document)
        return document

    def list_documents(self, workspace_id: int) -> List[Document]:
        return (
            self.db.query(Document)
            .filter(Document.workspace_id == workspace_id)
            .order_by(Document.created_at.desc())
            .all()
        )

    # --- helpers ---------------------------------------------------------

    def _unique_join_code(self) -> str:
        """A code no live workspace is using. Collisions are vanishingly rare
        (32^8), but a duplicate would violate the unique index at commit time."""
        for _ in range(10):
            code = generate_join_code()
            exists = self.db.query(Workspace.id).filter(Workspace.join_code == code).first()
            if exists is None:
                return code
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not allocate a join code. Please try again.",
        )

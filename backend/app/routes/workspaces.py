"""
Workspace endpoints — shared study and research groups.

A workspace turns Ilm AI from a private notebook into somewhere a class, a lab,
or a reading group works on the same material together: share documents into
it, and every member can chat with the AI over them, quiz themselves on them,
and build learning plans from them.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.user import User
from ..models.workspace import Workspace, WorkspaceMember, WorkspaceRole
from ..schemas.workspace import (
    JoinByCodeRequest,
    MemberRoleUpdate,
    SharedDocumentResponse,
    WorkspaceCreate,
    WorkspaceDetailResponse,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdate,
)
from ..services.auth import get_current_user_required
from ..services.workspace import WorkspaceService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def _service(db: Session = Depends(get_db)) -> WorkspaceService:
    return WorkspaceService(db)


def _to_response(
    service: WorkspaceService,
    workspace: Workspace,
    membership: Optional[WorkspaceMember],
) -> WorkspaceResponse:
    """Shape a workspace for the caller, revealing the join code only to
    members who can manage it."""
    can_manage = membership is not None and membership.can_manage
    return WorkspaceResponse(
        id=workspace.id,
        uuid=workspace.uuid,
        name=workspace.name,
        description=workspace.description,
        subject=workspace.subject,
        visibility=workspace.visibility,
        created_at=workspace.created_at,
        member_count=service.member_count(workspace.id),
        document_count=service.document_count(workspace.id),
        my_role=membership.role if membership else None,
        join_code=workspace.join_code if can_manage else None,
        join_code_enabled=workspace.join_code_enabled if can_manage else None,
    )


# === Browsing and creating ===


@router.get("", response_model=List[WorkspaceResponse])
async def list_my_workspaces(
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Every workspace the signed-in user belongs to."""
    workspaces = service.list_for_user(current_user.id)
    return [
        _to_response(service, w, service.get_membership(w.id, current_user.id)) for w in workspaces
    ]


@router.get("/discover", response_model=List[WorkspaceResponse])
async def discover_workspaces(
    subject: Optional[str] = Query(None, description="Filter by field of study"),
    search: Optional[str] = Query(None, description="Search names and descriptions"),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Public workspaces anyone can browse and join — the front door of the hub."""
    workspaces = service.discover(
        current_user.id, subject=subject, search=search, limit=limit, offset=offset
    )
    return [
        _to_response(service, w, service.get_membership(w.id, current_user.id)) for w in workspaces
    ]


@router.get("/subjects", response_model=List[dict])
async def list_subjects(
    current_user: User = Depends(get_current_user_required),
    db: Session = Depends(get_db),
):
    """Fields of study that public workspaces are using, with counts — the
    browse axis for Discover."""
    from sqlalchemy import func

    from ..models.workspace import WorkspaceVisibility

    rows = (
        db.query(Workspace.subject, func.count(Workspace.id))
        .filter(
            Workspace.visibility == WorkspaceVisibility.PUBLIC,
            Workspace.subject.isnot(None),
        )
        .group_by(Workspace.subject)
        .order_by(func.count(Workspace.id).desc())
        .limit(50)
        .all()
    )
    return [{"subject": subject, "workspaces": count} for subject, count in rows]


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    request: WorkspaceCreate,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Start a workspace. You become its owner."""
    workspace = service.create(
        user=current_user,
        name=request.name,
        description=request.description,
        subject=request.subject,
        visibility=request.visibility,
    )
    return _to_response(service, workspace, service.get_membership(workspace.id, current_user.id))


@router.post("/join", response_model=WorkspaceResponse)
async def join_with_code(
    request: JoinByCodeRequest,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Join a workspace with the code someone shared with you."""
    workspace = service.join_by_code(current_user, request.code)
    return _to_response(service, workspace, service.get_membership(workspace.id, current_user.id))


# === One workspace ===


@router.get("/{workspace_id}", response_model=WorkspaceDetailResponse)
async def get_workspace(
    workspace_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """A workspace and its members. Members only."""
    membership = service.require_member(workspace_id, current_user.id)
    workspace = service.get_workspace(workspace_id)
    base = _to_response(service, workspace, membership)
    return WorkspaceDetailResponse(
        **base.model_dump(),
        members=[
            WorkspaceMemberResponse(
                user_id=m.user_id,
                full_name=m.user.full_name if m.user else None,
                email=m.user.email if m.user else None,
                avatar_url=m.user.avatar_url if m.user else None,
                role=m.role,
                joined_at=m.joined_at,
            )
            for m in service.list_members(workspace_id)
        ],
    )


@router.post("/{workspace_id}/join", response_model=WorkspaceResponse)
async def join_public_workspace(
    workspace_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Join a public workspace found through Discover."""
    workspace = service.join_public(current_user, workspace_id)
    return _to_response(service, workspace, service.get_membership(workspace.id, current_user.id))


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: int,
    request: WorkspaceUpdate,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Rename a workspace or change its subject, visibility, or join code setting."""
    membership = service.require_manager(workspace_id, current_user.id)
    workspace = service.update(
        service.get_workspace(workspace_id),
        name=request.name,
        description=request.description,
        subject=request.subject,
        visibility=request.visibility,
        join_code_enabled=request.join_code_enabled,
    )
    return _to_response(service, workspace, membership)


@router.post("/{workspace_id}/join-code/rotate", response_model=WorkspaceResponse)
async def rotate_join_code(
    workspace_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Issue a new join code, invalidating the old one."""
    membership = service.require_manager(workspace_id, current_user.id)
    workspace = service.rotate_join_code(service.get_workspace(workspace_id))
    return _to_response(service, workspace, membership)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workspace(
    workspace_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Delete a workspace. Shared documents revert to private — nobody loses
    their uploads."""
    service.require_owner(workspace_id, current_user.id)
    service.delete(service.get_workspace(workspace_id))


@router.post("/{workspace_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
async def leave_workspace(
    workspace_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Leave a workspace. Your shared documents come back with you."""
    membership = service.require_member(workspace_id, current_user.id)
    if membership.role == WorkspaceRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transfer ownership before leaving, or delete the workspace.",
        )
    service.remove_member(workspace_id, current_user.id)


# === Members ===


@router.get("/{workspace_id}/members", response_model=List[WorkspaceMemberResponse])
async def list_members(
    workspace_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    service.require_member(workspace_id, current_user.id)
    return [
        WorkspaceMemberResponse(
            user_id=m.user_id,
            full_name=m.user.full_name if m.user else None,
            email=m.user.email if m.user else None,
            avatar_url=m.user.avatar_url if m.user else None,
            role=m.role,
            joined_at=m.joined_at,
        )
        for m in service.list_members(workspace_id)
    ]


@router.patch("/{workspace_id}/members/{user_id}", response_model=WorkspaceMemberResponse)
async def update_member_role(
    workspace_id: int,
    user_id: int,
    request: MemberRoleUpdate,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Promote a member to admin, or demote them back."""
    service.require_manager(workspace_id, current_user.id)
    membership = service.set_member_role(workspace_id, user_id, request.role)
    return WorkspaceMemberResponse(
        user_id=membership.user_id,
        full_name=membership.user.full_name if membership.user else None,
        email=membership.user.email if membership.user else None,
        avatar_url=membership.user.avatar_url if membership.user else None,
        role=membership.role,
        joined_at=membership.joined_at,
    )


@router.delete("/{workspace_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    workspace_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Remove someone from the workspace. Their shared documents go back to them."""
    service.require_manager(workspace_id, current_user.id)
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use leave to remove yourself.",
        )
    service.remove_member(workspace_id, user_id)


@router.post(
    "/{workspace_id}/members/{user_id}/transfer-ownership",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def transfer_ownership(
    workspace_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Hand the workspace over. You stay on as an admin."""
    service.require_owner(workspace_id, current_user.id)
    service.transfer_ownership(workspace_id, user_id)


# === Shared material ===


@router.get("/{workspace_id}/documents", response_model=List[SharedDocumentResponse])
async def list_workspace_documents(
    workspace_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Everything shared into this workspace, and who contributed it."""
    service.require_member(workspace_id, current_user.id)
    return [
        SharedDocumentResponse(
            id=d.id,
            title=d.title,
            original_filename=d.original_filename,
            file_type=d.file_type,
            status=d.status.value if hasattr(d.status, "value") else str(d.status),
            topic=d.topic,
            created_at=d.created_at,
            shared_by_id=d.user_id,
            shared_by_name=d.user.full_name or d.user.email if d.user else None,
            is_mine=d.user_id == current_user.id,
        )
        for d in service.list_documents(workspace_id)
    ]


@router.post(
    "/{workspace_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def share_document(
    workspace_id: int,
    document_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Share one of your documents with the workspace. Every member can then
    chat with it, quiz on it, and plan from it."""
    service.share_document(workspace_id, document_id, current_user)


@router.delete(
    "/{workspace_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unshare_document(
    workspace_id: int,
    document_id: int,
    current_user: User = Depends(get_current_user_required),
    service: WorkspaceService = Depends(_service),
):
    """Take a document back out of the workspace. It stays yours either way."""
    service.unshare_document(workspace_id, document_id, current_user)

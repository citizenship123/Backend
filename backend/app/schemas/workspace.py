"""Pydantic schemas for workspaces."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ..models.workspace import WorkspaceRole, WorkspaceVisibility


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(None, max_length=2000)
    subject: Optional[str] = Field(None, max_length=120)
    visibility: WorkspaceVisibility = WorkspaceVisibility.PRIVATE


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = Field(None, max_length=2000)
    subject: Optional[str] = Field(None, max_length=120)
    visibility: Optional[WorkspaceVisibility] = None
    join_code_enabled: Optional[bool] = None


class WorkspaceMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    full_name: Optional[str] = None
    email: Optional[str] = None
    avatar_url: Optional[str] = None
    role: WorkspaceRole
    joined_at: datetime


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: str
    name: str
    description: Optional[str] = None
    subject: Optional[str] = None
    visibility: WorkspaceVisibility
    created_at: datetime

    member_count: int = 0
    document_count: int = 0

    # The caller's own relationship to this workspace. `my_role` is None when
    # they are only browsing Discover and have not joined.
    my_role: Optional[WorkspaceRole] = None

    # Only sent to members who can manage the workspace — a join code is a
    # credential, not public metadata.
    join_code: Optional[str] = None
    join_code_enabled: Optional[bool] = None


class WorkspaceDetailResponse(WorkspaceResponse):
    members: List[WorkspaceMemberResponse] = []


class JoinByCodeRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=16)


class MemberRoleUpdate(BaseModel):
    role: WorkspaceRole


class SharedDocumentResponse(BaseModel):
    """A document as it appears inside a workspace, with who contributed it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: Optional[str] = None
    original_filename: str
    file_type: str
    status: str
    topic: Optional[str] = None
    created_at: datetime

    shared_by_id: int
    shared_by_name: Optional[str] = None
    is_mine: bool = False


class WorkspacePostCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    body: str = Field(min_length=1, max_length=4000)
    kind: Literal["topic", "question", "project", "update"] = "update"
    parent_id: Optional[int] = Field(None, gt=0)


class WorkspacePostUpdate(BaseModel):
    resolved: bool


class WorkspacePostResponse(BaseModel):
    id: int
    author_name: str
    kind: str
    body: str
    parent_id: Optional[int]
    resolved: bool
    created_at: datetime
    can_manage: bool

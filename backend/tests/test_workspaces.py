"""
Tests for workspaces — the sharing boundary that turns Ilm AI into a hub.

The rule under test throughout: you can read a document if you uploaded it, or
if it has been shared into a workspace you belong to. Nothing else.
"""

import pytest
from fastapi import HTTPException

from app.models.document import Document, DocumentStatus
from app.models.user import User
from app.models.workspace import (
    Workspace,
    WorkspaceMember,
    WorkspaceRole,
    WorkspaceVisibility,
)
from app.services.access import (
    get_owned_document,
    get_readable_document,
    readable_documents,
)
from app.services.workspace import WorkspaceService


@pytest.fixture
def other_user(db_session):
    user = User(email="other@example.com", hashed_password="x", full_name="Other Learner")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def third_user(db_session):
    user = User(email="third@example.com", hashed_password="x", full_name="Third Learner")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def service(db_session):
    return WorkspaceService(db_session)


def _doc(db, user_id, name="shared.pdf", workspace_id=None):
    doc = Document(
        user_id=user_id,
        original_filename=name,
        stored_filename=name,
        file_type="pdf",
        file_size=10,
        title=name,
        status=DocumentStatus.COMPLETED,
        workspace_id=workspace_id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


class TestCreateAndJoin:
    def test_creator_becomes_owner(self, service, test_user):
        ws = service.create(test_user, name="Organic Chemistry 201")

        membership = service.get_membership(ws.id, test_user.id)
        assert membership is not None
        assert membership.role == WorkspaceRole.OWNER
        assert ws.visibility == WorkspaceVisibility.PRIVATE

    def test_join_code_is_unique_and_readable(self, service, test_user):
        a = service.create(test_user, name="A")
        b = service.create(test_user, name="B")

        assert a.join_code != b.join_code
        assert len(a.join_code) == 8
        # No O/0 or I/1 — these get read aloud and retyped
        assert not set(a.join_code) & set("O0I1")

    def test_join_with_code_adds_member(self, service, test_user, other_user):
        ws = service.create(test_user, name="Thesis Group")

        service.join_by_code(other_user, ws.join_code)

        membership = service.get_membership(ws.id, other_user.id)
        assert membership is not None
        assert membership.role == WorkspaceRole.MEMBER

    def test_join_code_is_case_insensitive(self, service, test_user, other_user):
        ws = service.create(test_user, name="Physics")
        service.join_by_code(other_user, ws.join_code.lower())
        assert service.get_membership(ws.id, other_user.id) is not None

    def test_bad_join_code_is_rejected(self, service, other_user):
        with pytest.raises(HTTPException) as exc:
            service.join_by_code(other_user, "NOTACODE")
        assert exc.value.status_code == 404

    def test_disabled_join_code_is_rejected(self, service, test_user, other_user):
        ws = service.create(test_user, name="Closed")
        service.update(ws, join_code_enabled=False)

        with pytest.raises(HTTPException) as exc:
            service.join_by_code(other_user, ws.join_code)
        assert exc.value.status_code == 404

    def test_joining_twice_is_a_no_op(self, service, test_user, other_user):
        ws = service.create(test_user, name="Twice")
        service.join_by_code(other_user, ws.join_code)
        service.join_by_code(other_user, ws.join_code)

        assert service.member_count(ws.id) == 2

    def test_private_workspace_cannot_be_joined_publicly(self, service, test_user, other_user):
        ws = service.create(test_user, name="Private", visibility=WorkspaceVisibility.PRIVATE)
        with pytest.raises(HTTPException) as exc:
            service.join_public(other_user, ws.id)
        assert exc.value.status_code == 404


class TestDiscovery:
    def test_only_public_workspaces_are_discoverable(self, service, test_user, other_user):
        service.create(test_user, name="Secret Lab", visibility=WorkspaceVisibility.PRIVATE)
        public = service.create(
            test_user, name="Open Study Group", visibility=WorkspaceVisibility.PUBLIC
        )

        found = service.discover(other_user.id)

        assert [w.id for w in found] == [public.id]

    def test_discover_filters_by_subject(self, service, test_user, other_user):
        service.create(
            test_user, name="Bio", subject="Biology", visibility=WorkspaceVisibility.PUBLIC
        )
        service.create(
            test_user, name="Hist", subject="History", visibility=WorkspaceVisibility.PUBLIC
        )

        found = service.discover(other_user.id, subject="biol")

        assert [w.name for w in found] == ["Bio"]

    def test_discover_searches_name_and_description(self, service, test_user, other_user):
        service.create(
            test_user,
            name="Reading Group",
            description="We work through Kolmogorov together",
            visibility=WorkspaceVisibility.PUBLIC,
        )
        service.create(test_user, name="Other", visibility=WorkspaceVisibility.PUBLIC)

        assert len(service.discover(other_user.id, search="kolmogorov")) == 1


class TestDocumentAccess:
    def test_own_document_is_readable(self, db_session, test_user):
        doc = _doc(db_session, test_user.id)
        assert get_readable_document(db_session, doc.id, test_user.id) is not None

    def test_stranger_cannot_read_document(self, db_session, test_user, other_user):
        doc = _doc(db_session, test_user.id)
        assert get_readable_document(db_session, doc.id, other_user.id) is None

    def test_sharing_grants_read_to_members(self, db_session, service, test_user, other_user):
        ws = service.create(test_user, name="Shared")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, test_user.id)

        service.share_document(ws.id, doc.id, test_user)

        assert get_readable_document(db_session, doc.id, other_user.id) is not None

    def test_sharing_does_not_grant_read_to_non_members(
        self, db_session, service, test_user, other_user, third_user
    ):
        ws = service.create(test_user, name="Shared")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, test_user.id)
        service.share_document(ws.id, doc.id, test_user)

        assert get_readable_document(db_session, doc.id, third_user.id) is None

    def test_sharing_does_not_transfer_ownership(self, db_session, service, test_user, other_user):
        ws = service.create(test_user, name="Shared")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, test_user.id)
        service.share_document(ws.id, doc.id, test_user)

        # A member can read it but is not its owner, so cannot edit or delete it
        assert get_owned_document(db_session, doc.id, other_user.id) is None
        assert get_owned_document(db_session, doc.id, test_user.id) is not None

    def test_cannot_share_someone_elses_document(self, db_session, service, test_user, other_user):
        ws = service.create(test_user, name="Shared")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, test_user.id)

        with pytest.raises(HTTPException) as exc:
            service.share_document(ws.id, doc.id, other_user)
        assert exc.value.status_code == 404

    def test_cannot_share_into_a_workspace_you_are_not_in(
        self, db_session, service, test_user, other_user
    ):
        ws = service.create(test_user, name="Not yours")
        doc = _doc(db_session, other_user.id)

        with pytest.raises(HTTPException) as exc:
            service.share_document(ws.id, doc.id, other_user)
        assert exc.value.status_code == 404

    def test_unsharing_revokes_read(self, db_session, service, test_user, other_user):
        ws = service.create(test_user, name="Shared")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, test_user.id)
        service.share_document(ws.id, doc.id, test_user)

        service.unshare_document(ws.id, doc.id, test_user)

        assert get_readable_document(db_session, doc.id, other_user.id) is None

    def test_member_cannot_unshare_someone_elses_document(
        self, db_session, service, test_user, other_user
    ):
        ws = service.create(test_user, name="Shared")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, test_user.id)
        service.share_document(ws.id, doc.id, test_user)

        with pytest.raises(HTTPException) as exc:
            service.unshare_document(ws.id, doc.id, other_user)
        assert exc.value.status_code == 403

    def test_admin_can_unshare_anything_in_their_workspace(
        self, db_session, service, test_user, other_user
    ):
        ws = service.create(test_user, name="Moderated")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, other_user.id)
        service.share_document(ws.id, doc.id, other_user)

        # test_user is the owner, so may moderate
        service.unshare_document(ws.id, doc.id, test_user)

        db_session.refresh(doc)
        assert doc.workspace_id is None

    def test_readable_filter_spans_own_and_shared(self, db_session, service, test_user, other_user):
        ws = service.create(test_user, name="Both")
        service.join_by_code(other_user, ws.join_code)
        mine = _doc(db_session, other_user.id, name="mine.pdf")
        theirs = _doc(db_session, test_user.id, name="theirs.pdf")
        service.share_document(ws.id, theirs.id, test_user)
        _doc(db_session, test_user.id, name="private.pdf")  # never shared

        visible = db_session.query(Document).filter(readable_documents(other_user.id)).all()

        assert {d.original_filename for d in visible} == {"mine.pdf", "theirs.pdf"}


class TestMembership:
    def test_non_member_gets_404_not_403(self, service, test_user, other_user):
        """A private workspace's existence should not leak through probing."""
        ws = service.create(test_user, name="Hidden")
        with pytest.raises(HTTPException) as exc:
            service.require_member(ws.id, other_user.id)
        assert exc.value.status_code == 404

    def test_member_cannot_manage(self, service, test_user, other_user):
        ws = service.create(test_user, name="Group")
        service.join_by_code(other_user, ws.join_code)

        with pytest.raises(HTTPException) as exc:
            service.require_manager(ws.id, other_user.id)
        assert exc.value.status_code == 403

    def test_admin_can_manage_but_is_not_owner(self, service, test_user, other_user):
        ws = service.create(test_user, name="Group")
        service.join_by_code(other_user, ws.join_code)
        service.set_member_role(ws.id, other_user.id, WorkspaceRole.ADMIN)

        service.require_manager(ws.id, other_user.id)  # allowed
        with pytest.raises(HTTPException) as exc:
            service.require_owner(ws.id, other_user.id)
        assert exc.value.status_code == 403

    def test_owner_role_cannot_be_reassigned_directly(self, service, test_user, other_user):
        ws = service.create(test_user, name="Group")
        service.join_by_code(other_user, ws.join_code)

        with pytest.raises(HTTPException):
            service.set_member_role(ws.id, other_user.id, WorkspaceRole.OWNER)
        with pytest.raises(HTTPException):
            service.set_member_role(ws.id, test_user.id, WorkspaceRole.MEMBER)

    def test_owner_cannot_be_removed(self, service, test_user):
        ws = service.create(test_user, name="Group")
        with pytest.raises(HTTPException) as exc:
            service.remove_member(ws.id, test_user.id)
        assert exc.value.status_code == 400

    def test_removing_a_member_returns_their_documents(
        self, db_session, service, test_user, other_user
    ):
        ws = service.create(test_user, name="Group")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, other_user.id)
        service.share_document(ws.id, doc.id, other_user)

        service.remove_member(ws.id, other_user.id)

        db_session.refresh(doc)
        assert doc.workspace_id is None
        assert doc.user_id == other_user.id  # still theirs

    def test_transfer_ownership_demotes_previous_owner_to_admin(
        self, service, test_user, other_user
    ):
        ws = service.create(test_user, name="Group")
        service.join_by_code(other_user, ws.join_code)

        service.transfer_ownership(ws.id, other_user.id)

        assert service.get_membership(ws.id, other_user.id).role == WorkspaceRole.OWNER
        assert service.get_membership(ws.id, test_user.id).role == WorkspaceRole.ADMIN


class TestDeletion:
    def test_deleting_a_workspace_keeps_everyones_documents(
        self, db_session, service, test_user, other_user
    ):
        ws = service.create(test_user, name="Doomed")
        service.join_by_code(other_user, ws.join_code)
        doc = _doc(db_session, other_user.id)
        service.share_document(ws.id, doc.id, other_user)
        doc_id = doc.id

        service.delete(ws)

        survivor = db_session.query(Document).filter(Document.id == doc_id).first()
        assert survivor is not None
        assert survivor.user_id == other_user.id
        assert survivor.workspace_id is None

    def test_deleting_a_workspace_removes_memberships(
        self, db_session, service, test_user, other_user
    ):
        ws = service.create(test_user, name="Doomed")
        service.join_by_code(other_user, ws.join_code)
        ws_id = ws.id

        service.delete(ws)

        assert (
            db_session.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == ws_id).count()
            == 0
        )

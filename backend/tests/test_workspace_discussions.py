"""Exercise the discussion HTTP boundary against a real isolated SQLite database."""

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.models.user import User
from app.models.workspace import WorkspaceRole, WorkspaceVisibility
from app.routes.workspaces import _service, router
from app.services.auth import get_current_user_required
from app.services.workspace import WorkspaceService

# conftest blocks outgoing HTTP; these clients use only the in-process ASGI transport.
_httpx_send = httpx.Client.send


@pytest.fixture
def hub(db_session, test_user, monkeypatch):
    monkeypatch.setattr(httpx.Client, "send", _httpx_send)
    service = WorkspaceService(db_session)
    member = User(email="member@example.com", hashed_password="x", full_name="Student")
    outsider = User(email="outsider@example.com", hashed_password="x")
    db_session.add_all([member, outsider])
    db_session.commit()
    workspace = service.create(test_user, name="Research", visibility=WorkspaceVisibility.PUBLIC)
    service.join_public(member, workspace.id)
    other = service.create(test_user, name="Private lab")
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[_service] = lambda: service
    clients = []

    def client(user):
        app.dependency_overrides[get_current_user_required] = lambda: user
        result = TestClient(app)
        clients.append(result)
        return result

    yield client, workspace, other, member, outsider, service
    for item in clients:
        item.close()


def test_discussion_lifecycle_and_privacy(hub, test_user):
    client, ws, _, member, outsider, service = hub
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    question = owner.post(
        path, json={"body": "  How do we validate our experiment?  ", "kind": "topic"}
    ).json()
    assert question["body"] == "How do we validate our experiment?"
    assert question["created_at"].endswith("Z")
    assert "email" not in question and "author_id" not in question
    peer = client(member)
    assert peer.post(path, json={"body": "Unauthorized topic"}).status_code == 403
    reply = peer.post(path, json={"body": "Use a held-out sample.", "parent_id": question["id"]})
    assert reply.status_code == 201
    service.set_member_role(ws.id, member.id, WorkspaceRole.ADMIN)
    admin_topic = peer.post(path, json={"body": "Admin topic", "kind": "topic"})
    assert admin_topic.status_code == 201
    service.set_member_role(ws.id, member.id, WorkspaceRole.MEMBER)
    assert (
        next(post for post in peer.get(path).json() if post["id"] == question["id"])["can_manage"]
        is False
    )
    assert (
        next(post for post in peer.get(path).json() if post["id"] == admin_topic.json()["id"])[
            "can_manage"
        ]
        is False
    )
    assert peer.patch(f'{path}/{question["id"]}', json={"resolved": True}).status_code == 403
    assert peer.delete(f'{path}/{question["id"]}').status_code == 403
    assert peer.delete(f'{path}/{admin_topic.json()["id"]}').status_code == 403
    stranger = client(outsider)
    assert stranger.get(path).status_code == 404
    assert stranger.post(path, json={"body": "Intrusion"}).status_code == 404
    assert stranger.patch(f'{path}/{question["id"]}', json={"resolved": True}).status_code == 404
    assert stranger.delete(f'{path}/{question["id"]}').status_code == 404
    owner = client(test_user)
    assert owner.patch(f'{path}/{question["id"]}', json={"resolved": True}).status_code == 400
    assert (
        owner.get(path, params={"parent_id": question["id"]}).json()[0]["body"]
        == "Use a held-out sample."
    )
    assert owner.delete(f'{path}/{question["id"]}').status_code == 204
    assert owner.delete(f'{path}/{admin_topic.json()["id"]}').status_code == 204
    assert owner.get(path).json() == []
    assert owner.get(path, params={"parent_id": question["id"]}).status_code == 404


def test_validation_cross_workspace_and_nested_replies(hub, test_user):
    client, ws, other, member, _, _ = hub
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    for payload in (
        {"body": "   "},
        {"body": "a" * 4001},
        {"body": "x", "kind": "spam"},
        {"body": "x", "parent_id": -1},
    ):
        assert owner.post(path, json=payload).status_code == 422
    hidden = owner.post(
        f"/workspaces/{other.id}/posts", json={"body": "Private", "kind": "topic"}
    ).json()
    assert (
        owner.post(path, json={"body": "Cross workspace", "parent_id": hidden["id"]}).status_code
        == 404
    )
    assert owner.get(path, params={"parent_id": hidden["id"]}).status_code == 404
    question = owner.post(path, json={"body": "Question", "kind": "topic"}).json()
    reply = owner.post(path, json={"body": "Answer", "parent_id": question["id"]}).json()
    assert owner.post(path, json={"body": "Nested", "parent_id": reply["id"]}).status_code == 400
    assert owner.patch(f'{path}/{reply["id"]}', json={"resolved": True}).status_code == 400
    assert owner.post(path, json={"body": "Invalid root", "kind": "project"}).status_code == 400
    assert (
        owner.post(
            path, json={"body": "Invalid reply", "kind": "topic", "parent_id": question["id"]}
        ).status_code
        == 400
    )
    assert owner.get(path, params={"limit": 1000}).status_code == 422


def test_older_member_posts_remain_readable_but_are_not_topics(hub, test_user):
    from app.models.workspace import WorkspacePost

    client, ws, _, member, _, service = hub
    old = WorkspacePost(workspace_id=ws.id, author_id=member.id, kind="update", body="Old note")
    service.db.add(old)
    service.db.commit()
    owner = client(test_user)
    peer = client(member)
    assert [item["id"] for item in owner.get(f"/workspaces/{ws.id}/posts").json()] == [old.id]
    assert owner.get(f"/workspaces/{ws.id}/posts", params={"kind": "topic"}).json() == []
    assert (
        peer.post(
            f"/workspaces/{ws.id}/posts", json={"body": "New reply", "parent_id": old.id}
        ).status_code
        == 400
    )


def test_cursor_pagination_and_revoked_membership(hub, test_user):
    client, ws, _, member, _, service = hub
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    ids = [
        owner.post(path, json={"body": f"Post {i}", "kind": "topic"}).json()["id"] for i in range(3)
    ]
    peer = client(member)
    first = peer.get(path, params={"limit": 2}).json()
    assert [post["id"] for post in first] == ids[:0:-1]
    owner.post(path, json={"body": "New arrival", "kind": "topic"})
    second = peer.get(path, params={"limit": 2, "before": first[-1]["id"]}).json()
    assert [post["id"] for post in second] == [ids[0]]
    service.remove_member(ws.id, member.id)
    assert peer.get(path).status_code == 404
    assert peer.delete(f"{path}/{ids[0]}").status_code == 404
    owner = client(test_user)
    assert owner.delete(f"{path}/{ids[0]}").status_code == 204
    assert owner.delete(f"/workspaces/{ws.id}").status_code == 204
    from app.models.workspace import WorkspacePost

    assert service.db.query(WorkspacePost).filter_by(workspace_id=ws.id).count() == 0


def test_discovery_batches_counts_without_leaking_codes(hub, test_user, db_session):
    client, ws, _, member, _, service = hub
    for i in range(8):
        service.create(test_user, name=f"Group {i}", visibility=WorkspaceVisibility.PUBLIC)
    peer = client(member)
    queries = []
    connection = db_session.connection()

    def record(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    event.listen(connection, "before_cursor_execute", record)
    try:
        result = peer.get("/workspaces/discover")
    finally:
        event.remove(connection, "before_cursor_execute", record)
    assert result.status_code == 200
    assert len(queries) <= 5  # four list queries, plus an expired user refresh if needed
    rows = result.json()
    assert len(rows) == 9
    assert [row["id"] for row in rows] == sorted([row["id"] for row in rows], reverse=True)
    assert all(row["join_code"] is None for row in rows)
    assert next(row for row in rows if row["id"] == ws.id)["member_count"] == 2


def test_discussion_migration_roundtrip():
    import importlib.util
    from pathlib import Path

    from sqlalchemy import create_engine, inspect

    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    path = Path(__file__).parents[1] / "alembic/versions/e5a6b7c8d9f0_workspace_discussions.py"
    spec = importlib.util.spec_from_file_location("discussion_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys = ON")
        connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE workspaces (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("INSERT INTO users VALUES (1)")
        connection.exec_driver_sql("INSERT INTO workspaces VALUES (1)")
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            connection.exec_driver_sql(
                "INSERT INTO workspace_posts (id, workspace_id, author_id, kind, body) "
                "VALUES (1, 1, 1, 'question', 'Question')"
            )
            connection.exec_driver_sql(
                "INSERT INTO workspace_posts (id, workspace_id, author_id, parent_id, kind, body) "
                "VALUES (2, 1, 1, 1, 'question', 'Answer')"
            )
            connection.exec_driver_sql("DELETE FROM workspace_posts WHERE id = 1")
            assert connection.exec_driver_sql("SELECT COUNT(*) FROM workspace_posts").scalar() == 0
            migration.downgrade()
        assert "workspace_posts" not in inspect(connection).get_table_names()
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM workspaces").scalar() == 1
    engine.dispose()


def test_billing_retirement_preserves_existing_records():
    import importlib.util
    from pathlib import Path

    from sqlalchemy import create_engine

    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    path = Path(__file__).parents[1] / "alembic/versions/b2d3e4f5a6c7_drop_payments.py"
    spec = importlib.util.spec_from_file_location("billing_retirement", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE payments (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE subscriptions (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("INSERT INTO payments VALUES (1)")
        connection.exec_driver_sql("INSERT INTO subscriptions VALUES (1)")
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.downgrade()
        assert connection.exec_driver_sql("SELECT id FROM payments").scalar() == 1
        assert connection.exec_driver_sql("SELECT id FROM subscriptions").scalar() == 1
    engine.dispose()


def test_ai_mentions_thread_context_failure_and_limits(hub, test_user, monkeypatch):
    from app.ai.client import AIClientError

    client, ws, other, member, outsider, service = hub
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    calls = []

    def complete(messages, **kwargs):
        calls.append(messages)
        assert kwargs["timeout"] == 60.0 and kwargs["max_tokens"] == 1500
        return "A process has its own address space. #ilmai"

    monkeypatch.setattr("app.routes.workspaces.chat_completion", complete)
    owner.post(
        f"/workspaces/{other.id}/posts", json={"body": "SECRET OTHER WORKSPACE", "kind": "topic"}
    )
    root = owner.post(path, json={"body": "Operating systems", "kind": "topic"}).json()
    peer = client(member)
    started = peer.post(path, json={"body": "#ILMAI, explain processes.", "parent_id": root["id"]})
    assert started.status_code == 201
    thread = started.json()
    assert thread["kind"] == "ai_thread" and thread["parent_id"] == root["id"]
    assert [item["id"] for item in owner.get(path, params={"kind": "ai_thread"}).json()] == [
        thread["id"]
    ]
    replies = owner.get(path, params={"parent_id": thread["id"]}).json()
    assert len(replies) == 1 and replies[0]["kind"] == "ai"
    assert replies[0]["author_name"] == "Ilm AI"
    assert len(calls) == 1  # generated hashtags never recursively call the provider
    assert not peer.get(path, params={"kind": "topic"}).json()[0]["can_manage"]
    assert peer.get(path, params={"parent_id": root["id"]}).json()[0]["can_manage"]
    followup = peer.post(path, json={"body": "How about threads?", "parent_id": thread["id"]})
    assert followup.status_code == 201
    assert calls[-1][-1]["content"] == "How about threads?"
    assert calls[-1][1]["content"] == f'Discussion: {root["body"]}'
    assert calls[-1][2]["content"] == thread["body"]
    assert any(message["role"] == "assistant" for message in calls[-1])
    assert "SECRET" not in str(calls)
    assert owner.get(path, params={"parent_id": thread["id"]}).json()[0]["kind"] == "ai"
    assert (
        peer.post(path, json={"body": "Nested", "parent_id": replies[0]["id"]}).status_code == 400
    )
    for body in ("#ilmaix", "word#ilmai", "##ilmai", "ordinary message"):
        assert peer.post(path, json={"body": body, "parent_id": root["id"]}).status_code == 201
    assert len(calls) == 2
    owner = client(test_user)
    assert (
        owner.post(path, json={"body": "And memory?", "parent_id": thread["id"]}).status_code == 201
    )
    assert calls[-1][-1]["content"] == "And memory?"
    assert "ordinary message" not in str(calls[-1])
    peer = client(member)
    assert (
        peer.post(path, json={"body": "#ilmai too many", "parent_id": root["id"]}).status_code
        == 429
    )
    assert peer.post(path, json={"body": "Spoof", "kind": "ai"}).status_code == 422
    stranger = client(outsider)
    assert stranger.get(path, params={"kind": "ai_thread"}).status_code == 404
    assert (
        stranger.post(path, json={"body": "#ilmai", "parent_id": thread["id"]}).status_code == 404
    )
    assert len(calls) == 3

    def fail(*args, **kwargs):
        raise AIClientError("Provider secret should not appear")

    monkeypatch.setattr("app.routes.workspaces.chat_completion", fail)
    owner = client(test_user)
    saved = owner.post(path, json={"body": "#ilmai help", "parent_id": root["id"]})
    assert saved.status_code == 201
    error = owner.get(path, params={"parent_id": saved.json()["id"]}).json()[0]
    assert error["kind"] == "ai_error" and "secret" not in error["body"]
    assert any(
        post["id"] == saved.json()["id"]
        for post in owner.get(path, params={"kind": "ai_thread"}).json()
    )
    assert owner.delete(f'{path}/{root["id"]}').status_code == 204
    from app.models.workspace import WorkspacePost

    assert service.db.query(WorkspacePost).filter_by(workspace_id=ws.id).count() == 0


def test_discussion_category_filter_applies_before_cursor(hub, test_user):
    client, ws, _, _, outsider, _ = hub
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    ids = []
    for title in ["First", "Second", "Third", "Fourth", "Fifth"]:
        result = owner.post(path, json={"body": title, "kind": "topic"})
        ids.append(result.json()["id"])
    page = owner.get(path, params={"kind": "topic", "limit": 1}).json()
    assert [item["id"] for item in page] == [ids[4]]
    older = owner.get(path, params={"kind": "topic", "before": page[0]["id"]}).json()
    assert [item["id"] for item in older] == ids[3::-1]
    assert len(owner.get(path).json()) == 5
    assert owner.get(path, params={"kind": "ai"}).status_code == 422
    assert client(outsider).get(path, params={"kind": "topic"}).status_code == 404

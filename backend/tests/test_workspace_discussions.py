"""Exercise the discussion HTTP boundary against a real isolated SQLite database."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.ai import EmbeddingService
from app.config import settings
from app.models.document import Document
from app.models.user import User
from app.models.workspace import WorkspacePost, WorkspaceRole, WorkspaceVisibility
from app.routes.workspaces import _ai_session_factory, _service, answer_question, router
from app.services.access import get_readable_document
from app.services.auth import get_current_user_required
from app.services.chunking import chunking_service
from app.services.document import DocumentService, get_document_service
from app.services.workspace import WorkspaceService


@pytest.fixture
def hub(db_session, test_user, tmp_path, monkeypatch):
    service = WorkspaceService(db_session)
    # Uploads are written under the test's own directory and use the test session.
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    # Document processing also runs after the response, on the test connection.
    documents = DocumentService(
        db_session,
        EmbeddingService(),
        chunking_service,
        session_factory=lambda: Session(bind=db_session.connection()),
    )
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
    app.dependency_overrides[get_document_service] = lambda: documents
    # AI replies are written by a background task with a session of its own.
    # Give it one on the test's connection so it sees the same data.
    app.dependency_overrides[_ai_session_factory] = lambda: (
        lambda: Session(bind=db_session.connection())
    )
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
    # Only the owner and admins may create mini-groups.
    assert peer.post(path, json={"body": "Student topic", "kind": "topic"}).status_code == 403
    reply = peer.post(path, json={"body": "Use a held-out sample.", "parent_id": question["id"]})
    assert reply.status_code == 201
    assert (
        next(post for post in peer.get(path).json() if post["id"] == question["id"])["can_manage"]
        is False
    )
    assert peer.patch(f'{path}/{question["id"]}', json={"resolved": True}).status_code == 403
    assert peer.delete(f'{path}/{question["id"]}').status_code == 403
    assert peer.delete(f'{path}/{reply.json()["id"]}').status_code == 204
    reply = peer.post(path, json={"body": "Use a held-out sample.", "parent_id": question["id"]})
    service.set_member_role(ws.id, member.id, WorkspaceRole.ADMIN)
    promoted_topic = client(member).post(path, json={"body": "Admin topic", "kind": "topic"})
    assert promoted_topic.status_code == 201
    service.set_member_role(ws.id, member.id, WorkspaceRole.MEMBER)
    owner = client(test_user)
    assert owner.delete(f'{path}/{promoted_topic.json()["id"]}').status_code == 204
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


def _ai(monkeypatch, reply="A process has its own address space. #ilmai"):
    """Replace the model with a recorder; returns the list of prompts it received."""
    prompts = []

    def complete(messages, **kwargs):
        prompts.append(messages)
        assert kwargs["timeout"] == 60.0 and kwargs["max_tokens"] == 1500
        return reply

    monkeypatch.setattr("app.routes.workspaces.chat_completion", complete)
    return prompts


def test_ilmai_mention_is_answered_inline_in_the_same_mini_group(hub, test_user, monkeypatch):
    client, ws, other, member, outsider, service = hub
    prompts = _ai(monkeypatch)
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    owner.post(
        f"/workspaces/{other.id}/posts", json={"body": "SECRET OTHER WORKSPACE", "kind": "topic"}
    )
    group = owner.post(path, json={"body": "Operating systems", "kind": "topic"}).json()
    owner.post(path, json={"body": "Welcome everyone", "parent_id": group["id"]})

    peer = client(member)
    asked = peer.post(path, json={"body": "#ILMAI, explain processes.", "parent_id": group["id"]})
    assert asked.status_code == 201
    question = asked.json()
    # The message stays an ordinary message in the mini-group: no AI thread.
    assert question["kind"] == "update" and question["parent_id"] == group["id"]
    assert question["asks_ai"] is True

    newest_first = owner.get(path, params={"parent_id": group["id"]}).json()
    answer = newest_first[0]
    assert answer["kind"] == "ai" and answer["author_name"] == "Ilm AI"
    assert answer["parent_id"] == group["id"]
    assert answer["reply_to_id"] == question["id"]
    assert answer["reply_to_author"] == "Student"
    assert answer["reply_to_excerpt"] == "#ILMAI, explain processes."
    assert [post["id"] for post in newest_first[1:]] == [question["id"], question["id"] - 1]

    # The prompt names who said what and ends with the question being answered.
    assert len(prompts) == 1  # the #ilmai in the generated answer did not call the model again
    assert "from Student" in prompts[0][0]["content"]
    assert prompts[0][1]["content"] == "Mini-group: Operating systems"
    assert prompts[0][2]["content"] == "Test User: Welcome everyone"
    assert prompts[0][-1] == {"role": "user", "content": "Student: #ILMAI, explain processes."}
    assert "SECRET" not in str(prompts)

    # Mini-groups cannot be nested, AI rows cannot be forged, AI threads are gone.
    assert peer.post(path, json={"body": "Nested", "parent_id": answer["id"]}).status_code == 400
    assert peer.post(path, json={"body": "Spoof", "kind": "ai"}).status_code == 422
    assert owner.get(path, params={"kind": "ai_thread"}).status_code == 422
    for body in ("#ilmaix", "word#ilmai", "##ilmai", "ordinary message"):
        assert peer.post(path, json={"body": body, "parent_id": group["id"]}).status_code == 201
    assert len(prompts) == 1
    assert (
        client(outsider).post(path, json={"body": "#ilmai", "parent_id": group["id"]}).status_code
        == 404
    )

    # Deleting the question removes its answer; deleting the mini-group removes the rest.
    assert client(member).delete(f'{path}/{question["id"]}').status_code == 204
    remaining = client(test_user).get(path, params={"parent_id": group["id"]}).json()
    assert all(post["kind"] != "ai" for post in remaining)
    assert client(test_user).delete(f'{path}/{group["id"]}').status_code == 204
    assert service.db.query(WorkspacePost).filter_by(workspace_id=ws.id).count() == 0


def test_is_mine_marks_only_the_callers_own_messages(hub, test_user, monkeypatch):
    """Native clients align chat bubbles with `is_mine`; it must never leak ids."""
    client, ws, _, member, _, _ = hub
    _ai(monkeypatch)
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    group = owner.post(path, json={"body": "General", "kind": "topic"}).json()
    assert group["is_mine"] is True
    mine = owner.post(path, json={"body": "Hello", "parent_id": group["id"]}).json()
    assert mine["is_mine"] is True

    peer = client(member)
    asked = peer.post(path, json={"body": "#ilmai what is entropy?", "parent_id": group["id"]})
    assert asked.json()["is_mine"] is True

    seen_by_peer = peer.get(path, params={"parent_id": group["id"]}).json()
    by_id = {post["id"]: post for post in seen_by_peer}
    assert by_id[mine["id"]]["is_mine"] is False
    assert by_id[asked.json()["id"]]["is_mine"] is True
    answer = next(post for post in seen_by_peer if post["kind"] == "ai")
    # The AI's answer belongs to nobody, not to whoever asked.
    assert answer["is_mine"] is False
    assert all("author_id" not in post for post in seen_by_peer)


def test_simultaneous_questions_each_get_their_own_context_and_answer(hub, test_user, monkeypatch):
    client, ws, _, member, _, service = hub
    db = service.db
    group = WorkspacePost(workspace_id=ws.id, author_id=test_user.id, kind="topic", body="Biology")
    db.add(group)
    db.commit()
    # Two members ask before either answer exists.
    first = WorkspacePost(
        workspace_id=ws.id,
        author_id=test_user.id,
        parent_id=group.id,
        kind="update",
        body="#ilmai what is mitosis?",
        asks_ai=True,
    )
    second = WorkspacePost(
        workspace_id=ws.id,
        author_id=member.id,
        parent_id=group.id,
        kind="update",
        body="#ilmai what is osmosis?",
        asks_ai=True,
    )
    db.add_all([first, second])
    db.commit()
    first_id, second_id = first.id, second.id

    prompts = []

    def complete(messages, **_kwargs):
        prompts.append(messages)
        return f"Answer for: {messages[-1]['content']}"

    monkeypatch.setattr("app.routes.workspaces.chat_completion", complete)
    # The answers arrive in the opposite order to the questions.
    answer_question(db, second_id)
    answer_question(db, first_id)
    answer_question(db, first_id)  # a repeated task must not answer twice

    assert len(prompts) == 2
    second_prompt, first_prompt = prompts
    # Each prompt is the conversation up to its own question, nothing later.
    assert first_prompt[-1]["content"] == "Test User: #ilmai what is mitosis?"
    assert "osmosis" not in str(first_prompt)
    assert second_prompt[-1]["content"] == "Student: #ilmai what is osmosis?"
    assert "from Student" in second_prompt[0]["content"]

    answers = {
        post.reply_to_id: post.body for post in db.query(WorkspacePost).filter_by(kind="ai").all()
    }
    assert answers == {
        first_id: "Answer for: Test User: #ilmai what is mitosis?",
        second_id: "Answer for: Student: #ilmai what is osmosis?",
    }


def test_ai_panel_shows_every_ai_exchange_in_the_group(hub, test_user, monkeypatch):
    client, ws, _, member, outsider, service = hub
    prompts = _ai(monkeypatch, reply="Here is the answer.")
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    feed = f"/workspaces/{ws.id}/ai-chat"
    group = owner.post(path, json={"body": "Chemistry", "kind": "topic"}).json()
    inline = owner.post(path, json={"body": "#ilmai what is pH?", "parent_id": group["id"]}).json()

    peer = client(member)
    # Asked from the AI panel: no mini-group and no #ilmai needed.
    direct = peer.post(path, json={"body": "What is a mole?", "ask_ai": True})
    assert direct.status_code == 201
    assert direct.json()["parent_id"] is None and direct.json()["asks_ai"] is True
    # A plain message still has to go inside a mini-group.
    assert peer.post(path, json={"body": "hello"}).status_code == 400
    owner = client(test_user)
    assert owner.post(path, json={"body": "x", "kind": "topic", "ask_ai": True}).status_code == 400
    peer = client(member)

    # Panel questions follow earlier panel exchanges, not mini-group chatter.
    assert prompts[-1][-1]["content"] == "Student: What is a mole?"
    assert "pH" not in str(prompts[-1])

    exchanges = peer.get(feed).json()
    assert [item["question"]["id"] for item in exchanges] == [direct.json()["id"], inline["id"]]
    assert exchanges[0]["topic_id"] is None and exchanges[0]["topic_name"] is None
    assert exchanges[1]["topic_id"] == group["id"] and exchanges[1]["topic_name"] == "Chemistry"
    assert all(item["answer"]["body"] == "Here is the answer." for item in exchanges)
    assert exchanges[1]["question"]["author_name"] == "Test User"
    assert "email" not in str(exchanges)

    # Panel questions and answers are not listed as mini-groups.
    assert [post["id"] for post in owner.get(path).json()] == [group["id"]]
    older = peer.get(feed, params={"before": direct.json()["id"], "limit": 1}).json()
    assert [item["question"]["id"] for item in older] == [inline["id"]]
    assert client(outsider).get(feed).status_code == 404


def test_unanswered_failed_and_rate_limited_ai_questions(hub, test_user, monkeypatch):
    from app.ai.client import AIClientError

    client, ws, _, member, _, service = hub
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    feed = f"/workspaces/{ws.id}/ai-chat"

    # Until the model responds, the question is shown without an answer.
    monkeypatch.setattr("app.routes.workspaces._answer_in_background", lambda *_args: None)
    pending = owner.post(path, json={"body": "Still thinking?", "ask_ai": True}).json()
    assert owner.get(feed).json()[0] == {
        "question": pending,
        "answer": None,
        "topic_id": None,
        "topic_name": None,
    }
    monkeypatch.undo()

    def fail(*_args, **_kwargs):
        raise AIClientError("Provider secret should not appear")

    monkeypatch.setattr("app.routes.workspaces.chat_completion", fail)
    failed = owner.post(path, json={"body": "Will this work?", "ask_ai": True}).json()
    exchange = owner.get(feed).json()[0]
    assert exchange["question"]["id"] == failed["id"]
    assert exchange["answer"]["kind"] == "ai_error"
    assert "secret" not in exchange["answer"]["body"].lower()

    peer = client(member)
    for _ in range(5):
        assert peer.post(path, json={"body": "again", "ask_ai": True}).status_code == 201
    limited = peer.post(path, json={"body": "too many", "ask_ai": True})
    assert limited.status_code == 429 and limited.headers["Retry-After"] == "60"
    # Ordinary messages are not limited by AI usage.
    group = client(test_user).post(path, json={"body": "Physics", "kind": "topic"}).json()
    assert (
        client(member).post(path, json={"body": "hi", "parent_id": group["id"]}).status_code == 201
    )


def test_ai_thread_migration_flattens_threads_into_their_mini_group():
    import importlib.util
    from pathlib import Path

    from sqlalchemy import create_engine

    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    versions = Path(__file__).parents[1] / "alembic/versions"

    def load(name):
        spec = importlib.util.spec_from_file_location(name, versions / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE workspaces (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("INSERT INTO users VALUES (1)")
        connection.exec_driver_sql("INSERT INTO workspaces VALUES (1)")
        with Operations.context(MigrationContext.configure(connection)):
            load("e5a6b7c8d9f0_workspace_discussions").upgrade()
            rows = [
                (1, None, "topic", "Mini-group"),
                (2, 1, "update", "plain message"),
                (3, 1, "ai_thread", "#ilmai first question"),
                (4, 3, "ai", "first answer"),
                (5, 3, "update", "follow-up question"),
                (6, 3, "ai_error", "failed answer"),
            ]
            for row in rows:
                connection.exec_driver_sql(
                    "INSERT INTO workspace_posts (id, workspace_id, author_id, parent_id, kind, body)"
                    " VALUES (?, 1, 1, ?, ?, ?)",
                    row,
                )
            migration = load("c9e1f3a4b5d6_inline_ai_replies")
            migration.upgrade()
            migrated = connection.exec_driver_sql(
                "SELECT id, parent_id, kind, reply_to_id, asks_ai FROM workspace_posts ORDER BY id"
            ).fetchall()
            assert [tuple(row) for row in migrated] == [
                (1, None, "topic", None, 0),
                (2, 1, "update", None, 0),
                (3, 1, "update", None, 1),  # the thread opener is now a message that asked AI
                (4, 1, "ai", 3, 0),
                (5, 1, "update", None, 1),
                (6, 1, "ai_error", 5, 0),
            ]
            migration.downgrade()
            columns = {
                row[1] for row in connection.exec_driver_sql("PRAGMA table_info(workspace_posts)")
            }
            assert "reply_to_id" not in columns and "asks_ai" not in columns
    engine.dispose()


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


NOTES = ("notes.txt", b"Photosynthesis converts light energy into chemical energy.", "text/plain")


def test_member_uploads_a_file_straight_into_shared_documents(hub, test_user):
    client, ws, _, member, outsider, service = hub
    shared = f"/workspaces/{ws.id}/documents"

    peer = client(member)
    uploaded = peer.post(f"{shared}/upload", files={"file": NOTES}, data={"title": "Lecture 3"})
    assert uploaded.status_code == 201
    document = uploaded.json()
    assert document["title"] == "Lecture 3" and document["is_mine"] is True
    # The response is sent before processing; the background job then finishes it.
    assert document["status"] == "processing"
    assert "email" not in str(document)

    # It is the member's own document, and every member can now read it.
    stored = service.db.query(Document).filter_by(id=document["id"]).one()
    service.db.refresh(stored)
    assert stored.status.value == "completed"
    assert stored.user_id == member.id and stored.workspace_id == ws.id
    assert get_readable_document(service.db, document["id"], test_user.id) is not None
    assert get_readable_document(service.db, document["id"], outsider.id) is None

    listed = client(test_user).get(shared).json()
    assert [(item["id"], item["is_mine"]) for item in listed] == [(document["id"], False)]

    # The same checks as a library upload apply, and only members may upload.
    wrong_type = ("virus.exe", b"MZ", "application/octet-stream")
    assert client(member).post(f"{shared}/upload", files={"file": wrong_type}).status_code == 400
    assert client(outsider).post(f"{shared}/upload", files={"file": NOTES}).status_code == 404
    assert service.db.query(Document).count() == 1


def test_file_posted_in_a_mini_group_is_a_message_and_a_shared_document(hub, test_user):
    client, ws, _, member, outsider, service = hub
    path = f"/workspaces/{ws.id}/posts"
    owner = client(test_user)
    group = owner.post(path, json={"body": "Botany", "kind": "topic"}).json()
    message = owner.post(path, json={"body": "plain message", "parent_id": group["id"]}).json()

    peer = client(member)
    with_caption = peer.post(
        f'{path}/{group["id"]}/files', files={"file": NOTES}, data={"body": "  My notes  "}
    )
    assert with_caption.status_code == 201
    post = with_caption.json()
    assert post["parent_id"] == group["id"] and post["kind"] == "update"
    assert post["body"] == "My notes" and post["asks_ai"] is False
    assert post["attachment"]["original_filename"] == "notes.txt"
    assert post["attachment"]["status"] == "processing"

    # Without a caption the message is named after the file.
    bare = peer.post(f'{path}/{group["id"]}/files', files={"file": NOTES}).json()
    assert bare["body"] == "notes"

    # Other members see the attachment and can open the file.
    seen = client(test_user).get(path, params={"parent_id": group["id"]}).json()
    assert [item["attachment"] is not None for item in seen] == [True, True, False]
    document_id = post["attachment"]["id"]
    assert get_readable_document(service.db, document_id, test_user.id) is not None
    assert {
        item["id"] for item in client(test_user).get(f"/workspaces/{ws.id}/documents").json()
    } == {
        document_id,
        bare["attachment"]["id"],
    }

    # Files go into mini-groups only, and only from members.
    assert (
        client(member).post(f'{path}/{message["id"]}/files', files={"file": NOTES}).status_code
        == 400
    )
    assert (
        client(outsider).post(f'{path}/{group["id"]}/files', files={"file": NOTES}).status_code
        == 404
    )

    # Once the file is taken out of the workspace the message stays, without the link.
    assert client(member).delete(f"/workspaces/{ws.id}/documents/{document_id}").status_code == 204
    after = client(test_user).get(path, params={"parent_id": group["id"]}).json()
    unshared = next(item for item in after if item["id"] == post["id"])
    assert unshared["attachment"] is None and unshared["body"] == "My notes"


def test_members_reply_to_messages_in_the_same_mini_group(hub, test_user, monkeypatch):
    client, ws, _, member, _, _ = hub
    prompts = _ai(monkeypatch)
    owner = client(test_user)
    path = f"/workspaces/{ws.id}/posts"
    group = owner.post(path, json={"body": "Algorithms", "kind": "topic"}).json()
    elsewhere = owner.post(path, json={"body": "Databases", "kind": "topic"}).json()
    original = owner.post(path, json={"body": "Who has the notes?", "parent_id": group["id"]})
    original = original.json()
    foreign = owner.post(path, json={"body": "Other room", "parent_id": elsewhere["id"]}).json()

    peer = client(member)
    reply = peer.post(
        path, json={"body": "I do", "parent_id": group["id"], "reply_to_id": original["id"]}
    )
    assert reply.status_code == 201
    reply = reply.json()
    assert reply["reply_to_id"] == original["id"]
    assert reply["reply_to_author"] == "Test User"
    assert reply["reply_to_excerpt"] == "Who has the notes?"
    listed = owner.get(path, params={"parent_id": group["id"]}).json()
    assert (
        next(post for post in listed if post["id"] == reply["id"])["reply_to_id"] == original["id"]
    )

    # Only messages in the same mini-group can be quoted.
    for target in (foreign["id"], group["id"], 999999):
        status = peer.post(
            path, json={"body": "x", "parent_id": group["id"], "reply_to_id": target}
        ).status_code
        assert status in (400, 404)

    # A reply that asks Ilm AI tells the model which message it answers.
    peer.post(
        path,
        json={
            "body": "#ilmai is this right?",
            "parent_id": group["id"],
            "reply_to_id": reply["id"],
        },
    )
    assert prompts[-1][-1]["content"] == (
        'Student (replying to Student: "I do"): #ilmai is this right?'
    )

    # Deleting the quoted message keeps the reply, without its quote.
    owner = client(test_user)
    assert owner.delete(f'{path}/{original["id"]}').status_code == 204
    kept = next(
        post
        for post in owner.get(path, params={"parent_id": group["id"]}).json()
        if post["id"] == reply["id"]
    )
    assert kept["reply_to_id"] is None and kept["reply_to_excerpt"] is None

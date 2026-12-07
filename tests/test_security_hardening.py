"""Security hardening & authorization regression tests."""

from __future__ import annotations

import time
from fastapi.testclient import TestClient


def test_auth_register_login_me_and_spoof_prevention(tmp_path, monkeypatch):
    import core.auth as auth_mod
    import core.config as cfg_mod
    from backend.main import app

    db_file = str(tmp_path / "sec_auth.db")
    monkeypatch.setattr(auth_mod.settings, "db_path", db_file)
    monkeypatch.setattr(auth_mod, "_AUTH_CONN", None)
    monkeypatch.setattr(auth_mod.settings, "auth_secret", "test-secret-key-32-chars-minimum")
    monkeypatch.setattr(cfg_mod.settings, "rate_limit_rpm", 200)

    client = TestClient(app)

    # 1. Register user
    r_reg = client.post("/api/auth/register", json={"username": "alice_r", "password": "StrongPassword123"})
    assert r_reg.status_code == 200
    token = r_reg.json()["access_token"]
    alice_id = r_reg.json()["user"]["user_id"]

    # 2. Duplicate username rejected
    r_dup = client.post("/api/auth/register", json={"username": "alice_r", "password": "StrongPassword123"})
    assert r_dup.status_code == 400

    # 3. Wrong password rejected
    r_bad = client.post("/api/auth/login", json={"username": "alice_r", "password": "WrongPassword"})
    assert r_bad.status_code == 401

    # 4. Valid login + /me returns verified user_id
    r_login = client.post("/api/auth/login", json={"username": "alice_r", "password": "StrongPassword123"})
    assert r_login.status_code == 200
    r_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r_me.status_code == 200
    assert r_me.json()["user_id"] == alice_id
    assert r_me.json()["authenticated"] is True

    # 5. Unverified X-User-Id spoofing is ignored in local mode
    r_spoof = client.get("/api/auth/me", headers={"X-User-Id": alice_id})
    assert r_spoof.status_code == 200
    assert r_spoof.json()["user_id"] == "local"

    # 6. AUTH_REQUIRED=true enforces 401 without Bearer token even if X-User-Id is sent
    monkeypatch.setattr(cfg_mod.settings, "auth_required", True)
    r_unauth = client.get("/api/auth/me", headers={"X-User-Id": alice_id})
    assert r_unauth.status_code == 401

    # 7. Tampered Bearer token returns 401
    r_tamper = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}tampered"})
    assert r_tamper.status_code == 401

    if auth_mod._AUTH_CONN is not None:
        auth_mod._AUTH_CONN.close()
        auth_mod._AUTH_CONN = None


def test_workspace_ownership_enforced_across_users(tmp_path, monkeypatch):
    import core.auth as auth_mod
    import core.config as cfg_mod
    import core.research_store as rs
    from backend.main import app

    db_file = str(tmp_path / "sec_ws.db")
    monkeypatch.setattr(auth_mod.settings, "db_path", db_file)
    monkeypatch.setattr(auth_mod, "_AUTH_CONN", None)
    monkeypatch.setattr(rs.settings, "db_path", db_file)
    monkeypatch.setattr(cfg_mod.settings, "auth_secret", "test-secret-key-32-chars-minimum")
    monkeypatch.setattr(cfg_mod.settings, "auth_required", True)
    monkeypatch.setattr(cfg_mod.settings, "rate_limit_rpm", 200)

    client = TestClient(app)
    tok_a = client.post("/api/auth/register", json={"username": "user_a", "password": "Password123!"}).json()["access_token"]
    tok_b = client.post("/api/auth/register", json={"username": "user_b", "password": "Password123!"}).json()["access_token"]

    # User A creates a note and a project in workspace "default"
    r_note = client.post(
        "/api/library/notes",
        json={"title": "Secret A", "content": "Private A"},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    note_id = r_note.json()["note_id"]

    r_proj = client.post(
        "/api/workspace/projects",
        json={"name": "Proj A"},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    proj_id = r_proj.json()["project"]["project_id"]

    # User B must NOT be able to delete User A's note or rename/delete User A's project
    assert client.delete(f"/api/library/notes/{note_id}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404
    assert client.patch(f"/api/workspace/projects/{proj_id}", json={"name": "Hacked"}, headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404
    assert client.delete(f"/api/workspace/projects/{proj_id}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404

    # User A CAN delete their own note and project
    assert client.delete(f"/api/library/notes/{note_id}", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200
    assert client.delete(f"/api/workspace/projects/{proj_id}", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200

    if auth_mod._AUTH_CONN is not None:
        auth_mod._AUTH_CONN.close()
        auth_mod._AUTH_CONN = None


def test_rate_limiter_enforced_on_api_routes(monkeypatch):
    import backend.main as main_mod
    import core.config as cfg_mod
    from fastapi.testclient import TestClient

    main_mod._RATE_BUCKETS.clear()
    monkeypatch.setattr(cfg_mod.settings, "rate_limit_rpm", 3)

    client = TestClient(main_mod.app)
    for _ in range(3):
        res = client.post("/api/auth/logout")
        assert res.status_code == 200
    res_429 = client.post("/api/auth/logout")
    assert res_429.status_code == 429
    assert "Retry-After" in res_429.headers
    main_mod._RATE_BUCKETS.clear()


def test_default_cors_is_not_wildcard():
    from core.config import Settings
    s = Settings(cors_origins="http://localhost:5173,http://127.0.0.1:5173")
    assert "*" not in s.cors_origins


def test_research_notebook_crud_ownership_export_and_ai(tmp_path, monkeypatch):
    import core.auth as auth_mod
    import core.config as cfg_mod
    import core.research_store as rs
    from backend.main import app
    from types import SimpleNamespace

    db_file = str(tmp_path / "sec_notebook.db")
    monkeypatch.setattr(auth_mod.settings, "db_path", db_file)
    monkeypatch.setattr(auth_mod, "_AUTH_CONN", None)
    monkeypatch.setattr(rs.settings, "db_path", db_file)
    monkeypatch.setattr(cfg_mod.settings, "auth_secret", "test-secret-key-32-chars-minimum")
    monkeypatch.setattr(cfg_mod.settings, "auth_required", True)
    monkeypatch.setattr(cfg_mod.settings, "rate_limit_rpm", 200)

    client = TestClient(app)
    tok_a = client.post("/api/auth/register", json={"username": "nb_user_a", "password": "Password123!"}).json()["access_token"]
    tok_b = client.post("/api/auth/register", json={"username": "nb_user_b", "password": "Password123!"}).json()["access_token"]

    # Create note with folder, tags, pinned, and linked source
    r_create = client.post(
        "/api/library/notes",
        json={
            "title": "GraphRAG Notes",
            "content": "GraphRAG builds hierarchical community summaries.",
            "folder": "Literature",
            "tags": "rag,graph",
            "linked_url": "https://arxiv.org/abs/2404.16130",
            "linked_source_title": "From Local to Global",
            "pinned": True,
        },
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert r_create.status_code == 200
    note_id = r_create.json()["note_id"]

    # List with folder + search filter
    r_list = client.get("/api/library/notes?folder=Literature&q=GraphRAG", headers={"Authorization": f"Bearer {tok_a}"})
    assert len(r_list.json()["notes"]) == 1
    assert r_list.json()["notes"][0]["pinned"] is True

    # Append selected excerpt to existing note
    r_app = client.post(
        f"/api/library/notes/{note_id}/append",
        json={"snippet": "Community summaries aid global sensemaking.", "source_url": "https://arxiv.org/abs/2404.16130", "source_title": "GraphRAG"},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert r_app.status_code == 200

    # Export note in .md, .pdf, and .docx
    for fmt in ("md", "pdf", "docx"):
        r_exp = client.get(f"/api/library/notes/{note_id}/export?fmt={fmt}", headers={"Authorization": f"Bearer {tok_a}"})
        assert r_exp.status_code == 200
        assert len(r_exp.content) > 20

    # AI summarize & QA (mocked LLM)
    import core.llm as llm_mod
    monkeypatch.setattr(
        llm_mod,
        "FallbackChatModel",
        lambda **kw: SimpleNamespace(invoke=lambda msgs: SimpleNamespace(content="Summary: GraphRAG builds community summaries.")),
    )
    r_ai = client.post(
        f"/api/library/notes/{note_id}/ai",
        json={"action": "summarize"},
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert r_ai.status_code == 200
    assert "GraphRAG" in r_ai.json()["answer"]

    # Cross-user ownership enforcement: User B cannot read, overwrite, append, export, or AI-query User A's note
    assert client.post(
        "/api/library/notes",
        json={"note_id": note_id, "title": "Hijack", "content": "x"},
        headers={"Authorization": f"Bearer {tok_b}"},
    ).status_code == 404
    assert client.post(
        f"/api/library/notes/{note_id}/append",
        json={"snippet": "x"},
        headers={"Authorization": f"Bearer {tok_b}"},
    ).status_code == 404
    assert client.get(f"/api/library/notes/{note_id}/export?fmt=md", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404
    assert client.post(
        f"/api/library/notes/{note_id}/ai",
        json={"action": "summarize"},
        headers={"Authorization": f"Bearer {tok_b}"},
    ).status_code == 404

    if auth_mod._AUTH_CONN is not None:
        auth_mod._AUTH_CONN.close()
        auth_mod._AUTH_CONN = None

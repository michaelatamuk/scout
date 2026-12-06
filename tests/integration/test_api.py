from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

from scout.application.demo import seed_demo
from scout.interfaces.api.app import create_app


def client_for(settings, ctx) -> TestClient:
    seed_demo(ctx)
    app = create_app(settings)
    return TestClient(app, base_url="http://testserver")


def test_health_and_today(settings, ctx) -> None:
    client = client_for(settings, ctx)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["coverage"]["percent"] >= 75
    today = client.get("/api/today")
    assert today.status_code == 200
    assert len(today.json()["missions"]) == 1
    assert today.json()["brief"]
    assert "study_next" in today.json()
    assert "offers" in today.json()


def test_backup_download(settings, ctx) -> None:
    client = client_for(settings, ctx)
    response = client.get("/api/ops/backup")
    assert response.status_code == 200
    assert response.content.startswith(b"SQLite format 3")


def test_jobs_and_match(settings, ctx) -> None:
    client = client_for(settings, ctx)
    jobs = client.get("/api/jobs").json()["items"]
    assert len(jobs) == 3
    assert any(job["match"]["score"] <= 49 for job in jobs)
    job_id = jobs[0]["id"]
    detail = client.get(f"/api/jobs/{job_id}")
    assert detail.status_code == 200
    assert detail.json()["match"]


def test_create_mission(settings, ctx) -> None:
    client = client_for(settings, ctx)
    response = client.post(
        "/api/missions",
        json={"type": "market_scan", "title": "Scan the market", "goal": "Find roles", "start": False},
        headers={"X-Scout-Client": "web"},
    )
    assert response.status_code == 200
    mission_id = response.json()["id"]
    detail = client.get(f"/api/missions/{mission_id}")
    assert detail.status_code == 200
    assert len(detail.json()["steps"]) > 0


def test_tailor_and_approve_export(settings, ctx) -> None:
    client = client_for(settings, ctx)
    jobs = client.get("/api/jobs").json()["items"]
    job_id = jobs[0]["id"]
    tailored = client.post(f"/api/jobs/{job_id}/tailor", json={"kinds": ["cv"]}, headers={"X-Scout-Client": "web"})
    assert tailored.status_code == 200, tailored.text
    document = tailored.json()["documents"][0]
    assert document["claims"]
    assert all(claim["validation"] != "rejected" for claim in document["claims"])
    approved = client.post(
        f"/api/generated-documents/{document['id']}/approve-export",
        json={"formats": ["md"]},
        headers={"X-Scout-Client": "web"},
    )
    assert approved.status_code == 200, approved.text
    files = approved.json()["result"]["files"]
    assert files
    assert (settings.exports_dir / files[0]["path"].split("exports")[-1].lstrip("\\/")).exists() or __import__("pathlib").Path(files[0]["path"]).exists()


def test_profile_import_text_and_accept(settings, ctx) -> None:
    client = client_for(settings, ctx)
    imported = client.post(
        "/api/profile/import",
        data={"text": "Skills\nPython, PostgreSQL\nExperience\n2022 - 2025 Senior Backend Engineer"},
        headers={"X-Scout-Client": "web"},
    )
    assert imported.status_code == 200, imported.text
    proposals = imported.json()["proposals"]
    assert proposals
    accepted = client.post("/api/profile/import/accept", json={"proposals": proposals}, headers={"X-Scout-Client": "web"})
    assert accepted.status_code == 200
    assert len(accepted.json()["facts"]) > 0


def test_contact_block_is_not_a_name_or_role() -> None:
    from scout.application.profile import _infer_identity

    profile, preferences = _infer_identity(
        "Contact\n+972-52-6888171 (Mobile)\nmishat@gmail.com\nwww.linkedin.com/in/programishka\nTop Skills\nData Science\n",
        [],
    )
    assert profile["full_name"] != "Contact"
    assert "+972" not in profile["headline"]
    roles = [
        item.get("title", "") if isinstance(item, dict) else str(item)
        for item in preferences["target_roles"]
    ]
    assert all("+972" not in role for role in roles)


def test_secret_is_masked(settings, ctx) -> None:
    client = client_for(settings, ctx)
    stored = client.put("/api/settings/secrets/llm_api_key", json={"value": "sk-test-123456"}, headers={"X-Scout-Client": "web"})
    assert stored.status_code == 200
    assert stored.json()["hint"] == "56"
    settings_response = client.get("/api/settings").json()
    assert all("value" not in item for item in settings_response["secrets"])
    assert not any("sk-test" in str(item) for item in settings_response["secrets"])


def test_mutation_requires_client_header(settings, ctx) -> None:
    client = client_for(settings, ctx)
    response = client.post("/api/missions", json={"type": "market_scan", "title": "x", "goal": "y"})
    assert response.status_code == 403


def test_static_root_files_are_not_replaced_by_spa(settings, ctx) -> None:
    client = client_for(settings, ctx)
    manifest = client.get("/manifest.webmanifest")
    assert manifest.status_code == 200
    assert manifest.text.lstrip().startswith("{")
    worker = client.get("/sw.js")
    assert worker.status_code == 200
    assert "javascript" in worker.headers.get("content-type", "") or "importScripts" in worker.text
    icon = client.get("/icon.svg")
    assert icon.status_code == 200
    assert "<svg" in icon.text[:200]


def test_access_token_sets_cookie_and_unlocks(settings, ctx) -> None:
    protected = replace(settings, access_token="test-access-token")
    seed_demo(ctx)
    client = TestClient(create_app(protected), base_url="http://testserver")
    assert client.get("/").status_code == 401
    unlock = client.get("/?access=test-access-token", follow_redirects=False)
    assert unlock.status_code == 303
    assert "scout_access" in unlock.headers.get("set-cookie", "")
    assert client.get("/").status_code == 200
    assert client.get("/api/health").status_code == 200


def test_access_password_protects_every_route(settings, ctx) -> None:
    protected = replace(settings, access_user="scout", access_password="a-strong-password")
    seed_demo(ctx)
    client = TestClient(create_app(protected), base_url="http://testserver")
    assert client.get("/").status_code == 401
    assert client.get("/api/health").status_code == 401
    assert client.get("/", auth=("scout", "a-strong-password")).status_code == 200
    assert client.get("/api/health", auth=("scout", "a-strong-password")).status_code == 200

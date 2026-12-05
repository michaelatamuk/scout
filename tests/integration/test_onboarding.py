from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from scout.interfaces.api.app import create_app


def onboarding_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Profile.csv",
            "First Name,Last Name,Headline,Location,Summary\n"
            'Dana,Levi,Senior Backend Engineer,"Tel Aviv, Israel","Backend engineer."\n',
        )
        archive.writestr(
            "Positions.csv",
            "Title,Company Name,Location,Started On,Finished On,Description\n"
            "Senior Backend Engineer,Northwind,Tel Aviv,Jan 2022,Oct 2025,"
            '"Led a PostgreSQL migration."\n',
        )
        archive.writestr("Skills.csv", "Name\nPython\nPostgreSQL\nKafka\n")
    return buffer.getvalue()


def test_onboarding_status_import_and_complete(settings, ctx) -> None:
    client = TestClient(create_app(settings), base_url="http://testserver")
    headers = {"X-Scout-Client": "web"}

    status = client.get("/api/onboarding")
    assert status.status_code == 200
    assert status.json()["needed"] is True
    assert status.json()["facts"] == 0

    imported = client.post(
        "/api/onboarding/import",
        files={"file": ("linkedin.zip", onboarding_zip(), "application/zip")},
        headers=headers,
    )
    assert imported.status_code == 200, imported.text
    payload = imported.json()
    assert payload["identity"]["full_name"] == "Dana Levi"
    assert payload["source"] == "linkedin"
    assert payload["proposals"]

    completed = client.post(
        "/api/onboarding/complete",
        json={
            "identity": payload["identity"],
            "preferences": {
                "target_roles": [{"title": "Senior Backend Engineer"}],
                "locations": ["Tel Aviv"],
                "seniority": ["senior"],
                "remote_modes": ["hybrid"],
                "min_salary": 40000,
                "salary_currency": "ILS",
            },
            "constraints": {"work_authorization": ["IL"], "relocation": "none"},
            "proposals": payload["proposals"],
            "create_mission": True,
            "title": "Find a Senior Backend Engineer role",
            "goal": "Find senior backend roles in Tel Aviv and prepare the first application.",
        },
        headers=headers,
    )
    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["mission"]["id"].startswith("mission_")
    assert body["facts"]
    assert body["profile"]["profile"]["onboarding_completed_at"]

    after = client.get("/api/onboarding").json()
    assert after["needed"] is False
    assert after["next"] in {"mission", "done"}
    assert after["facts"] >= 4


def test_onboarding_skip_does_not_unlock_an_empty_profile(settings, ctx) -> None:
    client = TestClient(create_app(settings), base_url="http://testserver")
    response = client.post("/api/onboarding/skip", headers={"X-Scout-Client": "web"})
    assert response.status_code == 200
    assert response.json()["mission"]["id"].startswith("mission_")
    # A skipped onboarding with no name and no facts must keep the guide visible.
    assert client.get("/api/onboarding").json()["needed"] is True

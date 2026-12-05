from __future__ import annotations

import io
import zipfile

from scout.application import profile


def linkedin_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "Profile.csv",
            "First Name,Last Name,Headline,Location,Summary,Public Profile URL\n"
            'Dana,Levi,Senior Backend Engineer,"Tel Aviv, Israel",'
            '"Backend engineer with 6 years of experience.",https://linkedin.com/in/dana\n',
        )
        archive.writestr(
            "Positions.csv",
            "Title,Company Name,Location,Started On,Finished On,Description\n"
            'Senior Backend Engineer,Northwind,Tel Aviv,Jan 2022,Oct 2025,'
            '"Led a PostgreSQL migration that cut p95 latency by 35%.\nBuilt an event-driven pipeline."\n',
        )
        archive.writestr("Skills.csv", "Name\nPython\nPostgreSQL\nKafka\n")
        archive.writestr(
            "Education.csv",
            "School Name,Degree Name,Field Of Study,Started On,Finished On\n"
            "Tel Aviv University,B.Sc.,Computer Science,2014,2017\n",
        )
        archive.writestr(
            "Languages.csv",
            "Name,Proficiency\nHebrew,Native or bilingual proficiency\nEnglish,Professional working proficiency\n",
        )
    return buffer.getvalue()


def test_linkedin_export_builds_identity_and_proposals(ctx) -> None:
    result = profile.import_cv(ctx, filename="linkedin.zip", payload=linkedin_zip())
    assert result["source"] == "linkedin"
    assert result["identity"]["full_name"] == "Dana Levi"
    assert result["identity"]["country"] == "IL"
    assert result["suggestions"]["target_roles"] == ["Senior Backend Engineer"]
    assert result["suggestions"]["locations"] == ["Tel Aviv"]
    kinds = {item["kind"] for item in result["proposals"]}
    assert {"experience", "skill", "education", "language", "achievement"} <= kinds
    experience = next(item for item in result["proposals"] if item["kind"] == "experience")
    assert experience["organization"] == "Northwind"
    assert experience["start_date"] == "2022-01"


def test_linkedin_export_creates_facts_when_accepted(ctx) -> None:
    result = profile.import_cv(ctx, filename="linkedin.zip", payload=linkedin_zip())
    facts = profile.accept_proposals(ctx, result["proposals"])
    assert len(facts) >= 8
    assert any(fact["kind"] == "skill" and fact["title"] == "Python" for fact in facts)
    assert ctx.profile.list_cv_bases()

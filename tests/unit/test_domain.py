from __future__ import annotations

from scout.domain.applications import can_transition, require_transition
from scout.domain.approvals import content_hash, payload_hash, require_human
from scout.domain.enums import ApplicationState
from scout.domain.errors import Forbidden, StateError
from scout.domain.matching.extract import extract_requirements
from scout.domain.matching.relevance import is_relevant_job, location_kind, title_is_relevant
from scout.domain.matching.score import find_fact_for_skill, score_job
from scout.domain.normalize import detect_remote, detect_seniority, parse_salary
from scout.domain.tailoring.claims import validate_claim
from scout.domain.text import canonical_job_key, fold, normalize_text
from scout.domain.urls import assert_public_url


def test_salary_parsing_ils_range() -> None:
    parsed = parse_salary("Salary: ₪45,000 - 60,000 per month")
    assert parsed["salary_min"] == 45000
    assert parsed["salary_max"] == 60000
    assert parsed["salary_currency"] == "ILS"
    assert parsed["salary_period"] == "month"


def test_salary_parsing_k_suffix() -> None:
    parsed = parse_salary("$120k/year")
    assert parsed["salary_min"] == 120000
    assert parsed["salary_currency"] == "USD"
    assert parsed["salary_period"] == "year"


def test_remote_detection_hebrew() -> None:
    assert detect_remote("עבודה היברידית בתל אביב") == "hybrid"
    assert detect_remote("עבודה מהבית") == "remote"


def test_requirement_extraction_must_and_nice() -> None:
    reqs = extract_requirements(
        "Requirements:\n- 5+ years of Python experience\n- Kubernetes is required\n- Kafka is a plus\n"
    )
    by_skill = {req["skill"]: req for req in reqs}
    assert by_skill["python"]["kind"] == "must_have"
    assert by_skill["kubernetes"]["kind"] == "must_have"
    assert by_skill["kafka"]["kind"] == "nice_to_have"


def test_find_fact_for_skill_does_not_match_unrelated_fact() -> None:
    facts = [
        {"id": "f1", "kind": "skill", "title": "Python", "detail": "Python services", "verified": True},
        {"id": "f2", "kind": "skill", "title": "Docker", "detail": "Containers", "verified": True},
    ]
    assert find_fact_for_skill("python", facts)["id"] == "f1"
    assert find_fact_for_skill("kubernetes", facts) is None


def test_must_have_gap_caps_ready_score() -> None:
    job = {
        "id": "job_1",
        "title": "Senior Backend Engineer",
        "company": "Acme",
        "city": "Tel Aviv",
        "country": "IL",
        "remote_mode": "hybrid",
        "seniority": "senior",
        "description_text": "Requirements: Kubernetes is required. Python is required.",
        "salary_min": 45000,
        "salary_max": 60000,
        "salary_currency": "ILS",
        "salary_period": "month",
        "visa_sponsorship": "unknown",
    }
    requirements = [
        {"id": "r1", "kind": "must_have", "skill": "python", "quote": "Python is required.", "weight": 3},
        {"id": "r2", "kind": "must_have", "skill": "kubernetes", "quote": "Kubernetes is required.", "weight": 3},
    ]
    facts = [
        {
            "id": "f1",
            "kind": "skill",
            "title": "Python",
            "detail": "Python services",
            "verified": True,
            "updated_at": "2026-01-01",
        }
    ]
    profile = {
        "profile": {"country": "IL"},
        "preferences": {"target_roles": ["Backend Engineer"], "seniority": ["senior"], "locations": ["Tel Aviv"], "remote_modes": ["hybrid"], "min_salary": 40000, "salary_currency": "ILS"},
        "constraints": {"work_authorization": ["IL"], "relocation": "none"},
    }
    result = score_job(job, requirements, facts, profile)
    assert result.must_have_pass is False
    assert result.score <= 49
    assert result.potential >= result.score


def test_missing_authorization_is_neutral_for_israel_role() -> None:
    job = {
        "id": "job_auth",
        "title": "Senior Backend Engineer",
        "company": "Acme",
        "city": "Tel Aviv",
        "location": "Tel Aviv, Israel",
        "country": "IL",
        "remote_mode": "hybrid",
        "seniority": "senior",
        "description_text": "Python services.",
        "visa_sponsorship": "unknown",
    }
    profile = {
        "profile": {"country": "IL"},
        "preferences": {
            "target_roles": ["Backend Engineer"],
            "seniority": ["senior"],
            "locations": ["Petah Tikva"],
            "remote_modes": ["hybrid"],
        },
        "constraints": {"relocation": "none"},
    }
    result = score_job(job, [], [], profile)
    auth = next(item for item in result.components if item.key == "authorization")
    assert auth.awarded == 5
    assert "neutral" in auth.detail


def test_no_salary_floor_is_neutral_not_full_marks() -> None:
    job = {
        "id": "job_salary",
        "title": "Senior Backend Engineer",
        "company": "Acme",
        "city": "Tel Aviv",
        "country": "IL",
        "remote_mode": "hybrid",
        "seniority": "senior",
        "description_text": "Python services.",
        "visa_sponsorship": "unknown",
    }
    profile = {
        "profile": {"country": "IL"},
        "preferences": {
            "target_roles": ["Backend Engineer"],
            "seniority": ["senior"],
            "locations": ["Tel Aviv"],
            "remote_modes": ["hybrid"],
        },
        "constraints": {"work_authorization": ["IL"], "relocation": "none"},
    }
    result = score_job(job, [], [], profile)
    salary = next(item for item in result.components if item.key == "salary")
    assert salary.awarded == 5
    assert "neutral" in salary.detail


def test_seniority_does_not_match_inside_words() -> None:
    assert detect_seniority("Senior Data Engineer", "work with internal teams") == "senior"
    assert detect_seniority("Data Engineer", "internal platform teams") == "unknown"
    assert detect_seniority("Engineering Intern") == "intern"


def test_relevance_rejects_wrong_role_and_foreign_location() -> None:
    assert title_is_relevant("Senior Data Scientist")
    assert title_is_relevant("Machine Learning Engineer")
    assert not title_is_relevant("Executive Assistant")
    assert not title_is_relevant("Account Executive")
    israel = {"title": "Machine Learning Engineer", "location": "Tel Aviv, Israel", "city": "Tel Aviv"}
    foreign = {"title": "Executive Assistant", "location": "New York", "city": "New York"}
    assert location_kind(israel) == "israel"
    assert location_kind(foreign) == "foreign"
    assert is_relevant_job(israel)
    assert not is_relevant_job(foreign)


def test_irrelevant_role_is_capped_even_with_good_components() -> None:
    job = {
        "id": "job_wrong",
        "title": "Executive Assistant",
        "company": "Acme",
        "city": "New York",
        "location": "New York",
        "country": "IL",
        "remote_mode": "hybrid",
        "seniority": "senior",
        "description_text": "Support the leadership team.",
        "visa_sponsorship": "unknown",
    }
    profile = {
        "profile": {"country": "IL"},
        "preferences": {
            "target_roles": ["Machine Learning Engineer"],
            "seniority": ["senior"],
            "locations": ["Petah Tikva"],
            "remote_modes": ["hybrid"],
        },
        "constraints": {"work_authorization": ["IL"], "relocation": "none"},
    }
    result = score_job(job, [], [], profile)
    assert result.score <= 35
    assert result.verdict in {"poor", "blocked"}


def test_claim_number_validation_rejects_fabrication() -> None:
    fact = {"id": "f1", "kind": "achievement", "title": "Scale", "detail": "Handled 40M events/day", "metric": "40M events/day", "updated_at": "2026-01-01"}
    good, _reasons, _descr = validate_claim("Handled 40M events/day", ["f1"], {"f1": fact})
    bad, reasons, _descr = validate_claim("Handled 900M events/day", ["f1"], {"f1": fact})
    assert good == "grounded"
    assert bad == "rejected"
    assert "number_not_in_fact" in reasons


def test_application_state_machine() -> None:
    assert can_transition(ApplicationState.SHORTLISTED.value, ApplicationState.TAILORING.value)
    assert not can_transition(ApplicationState.APPLIED.value, ApplicationState.TAILORING.value)
    try:
        require_transition(ApplicationState.APPLIED.value, ApplicationState.TAILORING.value)
    except StateError as exc:
        assert exc.details["allowed"]
    else:
        raise AssertionError("expected StateError")


def test_approval_hash_and_human_actor() -> None:
    assert payload_hash("export_document", {"a": 1}) == payload_hash("export_document", {"a": 1})
    assert payload_hash("export_document", {"a": 1}) != payload_hash("export_document", {"a": 2})
    assert content_hash("abc") != content_hash("abd")
    try:
        require_human("worker")
    except Forbidden:
        pass
    else:
        raise AssertionError("agent actor must be refused")


def test_url_safety_blocks_private_and_allows_public() -> None:
    for url in ("http://127.0.0.1/", "http://169.254.169.254/", "file:///etc/passwd", "http://[::1]/"):
        try:
            assert_public_url(url, resolve=False)
        except Exception:
            continue
        raise AssertionError(f"should block {url}")
    assert assert_public_url("https://example.com/jobs", resolve=False).startswith("https://")


def test_normalization_key_stable() -> None:
    assert canonical_job_key("Senior Backend", "Acme Ltd.", "Tel Aviv") == canonical_job_key("Senior Backend", "Acme", "tel aviv")
    assert fold("Tel Aviv") == "tel aviv"
    assert normalize_text("  a \r\n\r\n b  ") == "a\n\nb"

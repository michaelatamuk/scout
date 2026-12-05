"""Shared enumerations. Values are persisted as lowercase strings."""

from __future__ import annotations

from enum import StrEnum


class FactKind(StrEnum):
    EXPERIENCE = "experience"
    ACHIEVEMENT = "achievement"
    SKILL = "skill"
    EDUCATION = "education"
    PROJECT = "project"
    LANGUAGE = "language"
    CERTIFICATION = "certification"
    OTHER = "other"


class JobStatus(StrEnum):
    OPEN = "open"
    STALE = "stale"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class InboxState(StrEnum):
    NEW = "new"
    SHORTLISTED = "shortlisted"
    HIDDEN = "hidden"
    ARCHIVED = "archived"


class RemoteMode(StrEnum):
    ONSITE = "onsite"
    HYBRID = "hybrid"
    REMOTE = "remote"
    UNKNOWN = "unknown"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"
    FREELANCE = "freelance"
    UNKNOWN = "unknown"


class Seniority(StrEnum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    STAFF = "staff"
    PRINCIPAL = "principal"
    LEAD = "lead"
    MANAGER = "manager"
    DIRECTOR = "director"
    UNKNOWN = "unknown"


class SourceMode(StrEnum):
    API = "api"
    RSS = "rss"
    EMAIL = "email"
    ASSISTED = "assisted"
    MANUAL = "manual"


class Compliance(StrEnum):
    ALLOWED = "allowed"
    CREDENTIALED = "credentialed"
    ASSISTED = "assisted"
    MANUAL = "manual"


class SourceHealth(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    NEEDS_CREDENTIAL = "needs_credential"
    BLOCKED = "blocked"
    DISABLED = "disabled"
    ASSISTED = "assisted"


class RunStatus(StrEnum):
    RUNNING = "running"
    OK = "ok"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MatchVerdict(StrEnum):
    STRONG = "strong"
    GOOD = "good"
    STRETCH = "stretch"
    POOR = "poor"
    BLOCKED = "blocked"


class EvidencePolarity(StrEnum):
    SUPPORT = "support"
    GAP = "gap"
    RISK = "risk"
    NEUTRAL = "neutral"


class EvidenceKind(StrEnum):
    MUST_HAVE = "must_have"
    NICE_TO_HAVE = "nice_to_have"
    RESPONSIBILITY = "responsibility"
    SKILL = "skill"
    SENIORITY = "seniority"
    LOCATION = "location"
    SALARY = "salary"
    LANGUAGE = "language"
    AUTHORIZATION = "authorization"
    INDUSTRY = "industry"
    VISA = "visa"
    NEGATIVE = "negative"


class DocumentKind(StrEnum):
    CV = "cv"
    COVER_LETTER = "cover_letter"
    ANSWER = "answer"
    OTHER = "other"


class DocumentStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    EXPORTED = "exported"
    SUPERSEDED = "superseded"


class ClaimValidation(StrEnum):
    GROUNDED = "grounded"
    NEEDS_REVIEW = "needs_review"
    REJECTED = "rejected"


class ApprovalKind(StrEnum):
    SUBMIT_APPLICATION = "submit_application"
    SEND_EMAIL = "send_email"
    EXPORT_DOCUMENT = "export_document"
    SHARE_DOCUMENT = "share_document"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
    FAILED = "failed"
    EXPIRED = "expired"


class ApplicationState(StrEnum):
    DISCOVERED = "discovered"
    SHORTLISTED = "shortlisted"
    TAILORING = "tailoring"
    APPROVED = "approved"
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class FollowUpStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    DISMISSED = "dismissed"


class InterviewStatus(StrEnum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class WorkerRunStatus(StrEnum):
    RUNNING = "running"
    OK = "ok"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"

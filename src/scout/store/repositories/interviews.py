"""Interviews, questions, STAR stories, and company research."""

from __future__ import annotations

import json
from typing import Any

from ...domain.clock import utc_now
from ...domain.ids import new_id
from .base import BaseRepo


class InterviewRepo(BaseRepo):
    def create(self, fields: dict[str, Any]) -> dict[str, Any]:
        interview_id = new_id("int")
        now = utc_now()
        self.db.execute(
            "INSERT INTO interviews(id, application_id, job_id, stage, scheduled_at, duration_minutes, format, "
            "location, interviewer_json, status, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                interview_id,
                fields.get("application_id"),
                fields.get("job_id"),
                fields.get("stage", "screen"),
                fields.get("scheduled_at"),
                int(fields.get("duration_minutes", 45)),
                fields.get("format", "video"),
                fields.get("location", ""),
                json.dumps(fields.get("interviewers", []), ensure_ascii=False),
                fields.get("status", "scheduled"),
                fields.get("notes", ""),
                now,
                now,
            ),
        )
        return self.get(interview_id) or {}

    def get(self, interview_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM interviews WHERE id = ?", (interview_id,))
        if row is None:
            return None
        interview = self.decode(row, "interviewers") or {}
        interview["job"] = self.db.query_one("SELECT * FROM jobs WHERE id = ?", (interview.get("job_id"),))
        interview["application"] = self.db.query_one(
            "SELECT * FROM applications WHERE id = ?", (interview.get("application_id"),)
        )
        interview["questions"] = self.questions(interview_id)
        interview["stories"] = self.stories(interview_id)
        interview["study"] = self.study_topics(interview_id)
        interview["debriefs"] = self.debriefs(interview_id)
        interview["research"] = self.get_research(str(interview.get("job_id") or ""))
        return interview

    def list_interviews(self, status: str = "", upcoming: bool = False) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("i.status = ?")
            params.append(status)
        if upcoming:
            clauses.append("i.scheduled_at >= ?")
            params.append(utc_now())
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.db.query(
            f"SELECT i.*, j.title AS job_title, j.company AS job_company FROM interviews i "
            f"LEFT JOIN jobs j ON j.id = i.job_id {where} ORDER BY i.scheduled_at",
            tuple(params),
        )
        return [self.decode(row, "interviewers") or {} for row in rows]

    def update(self, interview_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {
            "stage",
            "scheduled_at",
            "duration_minutes",
            "format",
            "location",
            "interviewers",
            "status",
            "notes",
        }
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            if key == "interviewers":
                values["interviewer_json"] = json.dumps(value, ensure_ascii=False)
            else:
                values[key] = value
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE interviews SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), interview_id),
            )
        return self.get(interview_id) or {}

    def questions(self, interview_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM interview_questions WHERE interview_id = ? ORDER BY sort_order, created_at",
            (interview_id,),
        )
        return [self.decode(row, "fact_ids") or {} for row in rows]

    def debriefs(self, interview_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM interview_debriefs WHERE interview_id = ? ORDER BY created_at DESC",
            (interview_id,),
        )
        return [self.decode(row, "questions") or {} for row in rows]

    def add_debrief(
        self,
        interview_id: str,
        *,
        went_well: str,
        went_poorly: str,
        questions: list[str],
        next_step: str,
    ) -> dict[str, Any]:
        debrief_id = new_id("debrief")
        self.db.execute(
            "INSERT INTO interview_debriefs(id, interview_id, went_well, went_poorly, questions_json, next_step, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                debrief_id,
                interview_id,
                went_well,
                went_poorly,
                json.dumps(questions, ensure_ascii=False),
                next_step,
                utc_now(),
            ),
        )
        return self.db.query_one("SELECT * FROM interview_debriefs WHERE id = ?", (debrief_id,)) or {}

    def study_topics(self, interview_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM interview_study_topics WHERE interview_id = ? ORDER BY seq, created_at",
            (interview_id,),
        )
        return [self.decode(row, "resources") or {} for row in rows]

    def replace_study_topics(self, interview_id: str, topics: list[dict[str, Any]]) -> None:
        self.db.execute("DELETE FROM interview_study_topics WHERE interview_id = ?", (interview_id,))
        now = utc_now()
        for index, topic in enumerate(topics):
            self.db.execute(
                "INSERT INTO interview_study_topics(id, interview_id, seq, title, why, status, confidence, "
                "resources_json, practice, note, next_review_at, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    new_id("study"),
                    interview_id,
                    index,
                    topic.get("title", ""),
                    topic.get("why", ""),
                    topic.get("status", "todo"),
                    int(topic.get("confidence", 0)),
                    json.dumps(topic.get("resources", []), ensure_ascii=False),
                    topic.get("practice", ""),
                    topic.get("note", ""),
                    topic.get("next_review_at", ""),
                    now,
                    now,
                ),
            )

    def add_study_topic(self, interview_id: str, topic: dict[str, Any]) -> dict[str, Any]:
        row = self.db.query_one(
            "SELECT COALESCE(MAX(seq), -1) AS last FROM interview_study_topics WHERE interview_id = ?",
            (interview_id,),
        ) or {}
        topic_id = new_id("study")
        now = utc_now()
        self.db.execute(
            "INSERT INTO interview_study_topics(id, interview_id, seq, title, why, status, confidence, "
            "resources_json, practice, note, next_review_at, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                topic_id,
                interview_id,
                int(row.get("last") or 0) + 1,
                topic.get("title", ""),
                topic.get("why", ""),
                topic.get("status", "todo"),
                int(topic.get("confidence", 0)),
                json.dumps(topic.get("resources", []), ensure_ascii=False),
                topic.get("practice", ""),
                topic.get("note", ""),
                topic.get("next_review_at", ""),
                now,
                now,
            ),
        )
        return self.get_study_topic(topic_id) or {}

    def get_study_topic(self, topic_id: str) -> dict[str, Any] | None:
        row = self.db.query_one("SELECT * FROM interview_study_topics WHERE id = ?", (topic_id,))
        return self.decode(row, "resources") if row else None

    def add_study_review(
        self,
        topic_id: str,
        interview_id: str,
        *,
        result: str,
        confidence: int,
    ) -> dict[str, Any]:
        review_id = new_id("review")
        self.db.execute(
            "INSERT INTO interview_study_reviews(id, topic_id, interview_id, result, confidence, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (review_id, topic_id, interview_id, result, confidence, utc_now()),
        )
        return self.db.query_one("SELECT * FROM interview_study_reviews WHERE id = ?", (review_id,)) or {}

    def study_reviews(self, topic_id: str) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT * FROM interview_study_reviews WHERE topic_id = ? ORDER BY created_at DESC",
            (topic_id,),
        )

    def update_study_topic(self, topic_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"status", "confidence", "note", "next_review_at"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE interview_study_topics SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), topic_id),
            )
        row = self.db.query_one("SELECT * FROM interview_study_topics WHERE id = ?", (topic_id,))
        return self.decode(row, "resources") or {}

    def replace_questions(self, interview_id: str, questions: list[dict[str, Any]]) -> None:
        self.db.execute("DELETE FROM interview_questions WHERE interview_id = ?", (interview_id,))
        now = utc_now()
        for index, question in enumerate(questions):
            self.db.execute(
                "INSERT INTO interview_questions(id, interview_id, category, question, why, suggested_answer_md, "
                "fact_ids_json, source, sort_order, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    new_id("q"),
                    interview_id,
                    question.get("category", "role"),
                    question["question"],
                    question.get("why", ""),
                    question.get("suggested_answer_md", ""),
                    json.dumps(question.get("fact_ids", []), ensure_ascii=False),
                    question.get("source", "generated"),
                    index,
                    now,
                ),
            )

    def update_question(self, question_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"question", "why", "suggested_answer_md"}
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            values["source"] = "user"
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE interview_questions SET {assignments} WHERE id = ?",
                (*values.values(), question_id),
            )
        return self.db.query_one("SELECT * FROM interview_questions WHERE id = ?", (question_id,)) or {}

    def add_story(self, interview_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        story_id = new_id("star")
        now = utc_now()
        self.db.execute(
            "INSERT INTO star_stories(id, interview_id, title, situation, task, action, result, fact_ids_json, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                story_id,
                interview_id,
                fields.get("title", ""),
                fields.get("situation", ""),
                fields.get("task", ""),
                fields.get("action", ""),
                fields.get("result", ""),
                json.dumps(fields.get("fact_ids", []), ensure_ascii=False),
                now,
                now,
            ),
        )
        return self.db.query_one("SELECT * FROM star_stories WHERE id = ?", (story_id,)) or {}

    def stories(self, interview_id: str) -> list[dict[str, Any]]:
        rows = self.db.query(
            "SELECT * FROM star_stories WHERE interview_id = ? ORDER BY created_at", (interview_id,)
        )
        return [self.decode(row, "fact_ids") or {} for row in rows]

    def update_story(self, story_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        allowed = {"title", "situation", "task", "action", "result", "fact_ids"}
        values: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                continue
            if key == "fact_ids":
                values["fact_ids_json"] = json.dumps(value, ensure_ascii=False)
            else:
                values[key] = value
        if values:
            assignments = ", ".join(f"{key} = ?" for key in values)
            self.db.execute(
                f"UPDATE star_stories SET {assignments}, updated_at = ? WHERE id = ?",
                (*values.values(), utc_now(), story_id),
            )
        return self.db.query_one("SELECT * FROM star_stories WHERE id = ?", (story_id,)) or {}

    def get_research(self, job_id: str) -> dict[str, Any] | None:
        if not job_id:
            return None
        return self.decode(
            self.db.query_one("SELECT * FROM company_research WHERE job_id = ? ORDER BY updated_at DESC LIMIT 1", (job_id,)),
            "sources",
        )

    def put_research(self, job_id: str, company: str, content_md: str, sources: list[dict[str, Any]]) -> dict[str, Any]:
        existing = self.db.query_one("SELECT id FROM company_research WHERE job_id = ?", (job_id,))
        now = utc_now()
        if existing:
            self.db.execute(
                "UPDATE company_research SET content_md = ?, sources_json = ?, updated_at = ? WHERE id = ?",
                (content_md, json.dumps(sources, ensure_ascii=False), now, existing["id"]),
            )
            research_id = str(existing["id"])
        else:
            research_id = new_id("research")
            self.db.execute(
                "INSERT INTO company_research(id, job_id, company, content_md, sources_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (research_id, job_id, company, content_md, json.dumps(sources, ensure_ascii=False), now, now),
            )
        return self.decode(
            self.db.query_one("SELECT * FROM company_research WHERE id = ?", (research_id,)), "sources"
        ) or {}


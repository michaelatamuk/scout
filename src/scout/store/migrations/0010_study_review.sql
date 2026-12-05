-- Spaced repetition for interview study topics.

ALTER TABLE interview_study_topics ADD COLUMN next_review_at TEXT NOT NULL DEFAULT '';

-- First-run onboarding state. Empty means the user has not completed the guided setup.

ALTER TABLE profile ADD COLUMN onboarding_completed_at TEXT NOT NULL DEFAULT '';

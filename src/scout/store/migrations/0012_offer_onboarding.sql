-- Link an accepted offer to the onboarding mission it creates.

ALTER TABLE offers ADD COLUMN onboarding_mission_id TEXT NOT NULL DEFAULT '';

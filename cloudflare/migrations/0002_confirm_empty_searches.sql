ALTER TABLE subscriptions
ADD COLUMN pending_missing_count INTEGER NOT NULL DEFAULT 0;

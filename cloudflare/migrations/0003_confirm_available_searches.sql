ALTER TABLE subscriptions
ADD COLUMN pending_available_count INTEGER NOT NULL DEFAULT 0;

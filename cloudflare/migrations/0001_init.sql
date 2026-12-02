CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_user_id INTEGER NOT NULL,
    origin_code TEXT NOT NULL,
    origin_name TEXT NOT NULL,
    destination_code TEXT NOT NULL,
    destination_name TEXT NOT NULL,
    travel_date TEXT NOT NULL,
    track_availability INTEGER NOT NULL,
    track_price INTEGER NOT NULL,
    last_price_rub INTEGER,
    last_available INTEGER,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_subscriptions_active_date
    ON subscriptions(active, travel_date);

CREATE INDEX IF NOT EXISTS idx_subscriptions_owner
    ON subscriptions(telegram_user_id, active, travel_date);

CREATE TABLE IF NOT EXISTS user_states (
    telegram_user_id INTEGER PRIMARY KEY,
    step TEXT NOT NULL,
    data_json TEXT NOT NULL
);

-- Hangman game stats database schema
-- Usage:
--   psql -U postgres -c "CREATE DATABASE hangman;"
--   psql -U postgres -d hangman -f schema.sql

CREATE TABLE IF NOT EXISTS game_sessions (
    id            SERIAL PRIMARY KEY,
    word          TEXT NOT NULL,
    category      TEXT NOT NULL,
    result        TEXT NOT NULL CHECK (result IN ('win', 'loss')),
    wrong_guesses INT NOT NULL,
    total_guesses INT NOT NULL,
    hint_used     BOOLEAN NOT NULL DEFAULT false,
    duration_s    INT,
    played_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

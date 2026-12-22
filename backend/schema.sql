CREATE TABLE IF NOT EXISTS scores (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 game text NOT NULL CHECK (game IN ('land-it-or-die','blockcraft')),
 player varchar(24) NOT NULL,
 score integer NOT NULL CHECK (score BETWEEN 0 AND 1000000),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS scores_rank ON scores(game,score DESC,created_at,id);
CREATE TABLE IF NOT EXISTS messages (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 name varchar(100) NOT NULL,
 email varchar(254) NOT NULL,
 subject varchar(100) NOT NULL,
 message varchar(3000) NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 emailed_at timestamptz,
 attempts integer NOT NULL DEFAULT 0,
 next_attempt timestamptz NOT NULL DEFAULT now()
);

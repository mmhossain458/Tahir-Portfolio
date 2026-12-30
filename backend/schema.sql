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
CREATE TABLE IF NOT EXISTS portfolio_users (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 google_sub text UNIQUE NOT NULL, email text NOT NULL,
 display_name varchar(60) NOT NULL, picture text NOT NULL DEFAULT '',
 phone varchar(30) NOT NULL DEFAULT '', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS portfolio_sessions (
 token_hash text PRIMARY KEY, user_id bigint NOT NULL REFERENCES portfolio_users(id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL DEFAULT now()+interval '7 days'
);
CREATE TABLE IF NOT EXISTS oauth_attempts (
 state_hash text PRIMARY KEY, nonce text NOT NULL, verifier text NOT NULL,
 expires_at timestamptz NOT NULL DEFAULT now()+interval '10 minutes'
);
CREATE TABLE IF NOT EXISTS account_scores (
 game text NOT NULL CHECK(game IN ('blockcraft','land-it-or-die','castle-tower-fight','mathnova','chopper','neon-rainbow-clock')),
 user_id bigint NOT NULL REFERENCES portfolio_users(id) ON DELETE CASCADE,
 score integer NOT NULL CHECK(score BETWEEN 0 AND 1000000),
 PRIMARY KEY(game,user_id)
);
CREATE INDEX IF NOT EXISTS account_scores_rank ON account_scores(game,score DESC);

-- A login that someone allowed in the browser, until their app picks it up. A new one
-- replaces it.
CREATE TABLE app_logins (
    account_id uuid PRIMARY KEY REFERENCES accounts ON DELETE CASCADE,
    code_hash bytea NOT NULL UNIQUE,

    -- The hash of a secret that never leaves the app, so nobody else can use the code.
    verifier_hash bytea NOT NULL,
    expires_at timestamptz NOT NULL
);

CREATE TABLE accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Always lowercase, so one address cannot sign up twice.
    email text NOT NULL UNIQUE,
    password_hash text NOT NULL,

    -- False until the code sent to the email is used. Until then the account cannot
    -- log in, and signing up again with the same email replaces it.
    email_verified boolean NOT NULL DEFAULT false,

    -- Set by the developer directly in the database, because no request can.
    is_admin boolean NOT NULL DEFAULT false,

    -- The authenticator app's secret is saved during set up, and used once it is
    -- enabled. The last time step stops a code from working twice.
    totp_secret text,
    totp_enabled boolean NOT NULL DEFAULT false,
    totp_last_time_step bigint
);

CREATE TABLE sessions (
    token_hash bytea PRIMARY KEY,
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);

-- A login whose password was right and whose second step is still to come.
CREATE TABLE pending_logins (
    token_hash bytea PRIMARY KEY,
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    passkey_challenge bytea,
    failed_attempts integer NOT NULL DEFAULT 0,
    expires_at timestamptz NOT NULL
);

CREATE TABLE recovery_codes (
    code_hash bytea PRIMARY KEY,
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE
);

CREATE TABLE passkeys (
    id uuid PRIMARY KEY,
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    name text NOT NULL,
    credential_id bytea NOT NULL UNIQUE,
    public_key bytea NOT NULL,
    sign_count bigint NOT NULL
);

CREATE TABLE passkey_registrations (
    account_id uuid PRIMARY KEY REFERENCES accounts ON DELETE CASCADE,
    challenge bytea NOT NULL,
    expires_at timestamptz NOT NULL
);

-- Six-digit codes sent by email to confirm an address or to reset a password.
-- Each account has at most one code for each purpose, and a new one replaces it.
-- The row stays after a code is used up, so its daily count and wrong tries
-- carry over to the next code.
CREATE TABLE email_codes (
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    purpose text NOT NULL CHECK (
        purpose IN ('email_verification', 'email_change', 'password_reset')
    ),
    code_hash bytea NOT NULL,
    new_email text,
    failed_attempts integer NOT NULL DEFAULT 0,
    codes_sent_today integer NOT NULL DEFAULT 0,
    sent_on date,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (account_id, purpose)
);

-- Wrong second steps, counted across logins, so someone who knows the password
-- cannot keep starting new logins to guess an authenticator code.
CREATE TABLE second_step_failures (
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    failed_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX second_step_failures_by_account ON second_step_failures (account_id, failed_at);

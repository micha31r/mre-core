-- The row of a code stays after the code is used up, so its daily count carries
-- over to the next code.
ALTER TABLE email_codes
    ADD COLUMN codes_sent_today integer NOT NULL DEFAULT 0,
    ADD COLUMN sent_on date;

-- Wrong second steps, counted across logins, so someone who knows the password
-- cannot keep starting new logins to guess an authenticator code.
CREATE TABLE second_step_failures (
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    failed_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX second_step_failures_by_account ON second_step_failures (account_id, failed_at);

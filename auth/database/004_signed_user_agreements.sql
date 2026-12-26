-- What each account has agreed to, such as the terms of service. The app chooses the
-- types and versions, and keeps the text of each version.
CREATE TABLE signed_user_agreements (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    type text NOT NULL,
    version text NOT NULL,

    -- The app that showed the text, with the app's own version.
    app text NOT NULL,
    signed_at timestamptz NOT NULL DEFAULT now(),
    withdrawn_at timestamptz
);

-- An account signs each version once, and again only after withdrawing it.
CREATE UNIQUE INDEX signed_user_agreements_in_force
ON signed_user_agreements (account_id, type, version)
WHERE withdrawn_at IS NULL;

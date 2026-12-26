from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow


def list_agreements(connection: Connection[DictRow], account_id: UUID) -> list[DictRow]:
    """
    Return what the account has signed and not withdrawn, oldest first.
    """
    return connection.execute(
        """
        SELECT type, version, app, signed_at
        FROM signed_user_agreements
        WHERE account_id = %s AND withdrawn_at IS NULL
        ORDER BY signed_at
        """,
        [account_id],
    ).fetchall()


def sign_agreement(
    connection: Connection[DictRow],
    account_id: UUID,
    agreement_type: str,
    version: str,
    app: str,
) -> None:
    connection.execute(
        """
        INSERT INTO signed_user_agreements (account_id, type, version, app)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT DO NOTHING
        """,
        [
            account_id,
            agreement_type,
            version,
            app,
        ],
    )


def withdraw_agreement(
    connection: Connection[DictRow],
    account_id: UUID,
    agreement_type: str,
) -> None:
    """
    Withdraw every version of the agreement that the account has signed.
    """
    connection.execute(
        """
        UPDATE signed_user_agreements
        SET withdrawn_at = now()
        WHERE account_id = %s AND type = %s AND withdrawn_at IS NULL
        """,
        [
            account_id,
            agreement_type,
        ],
    )

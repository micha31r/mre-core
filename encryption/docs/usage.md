# Usage

## Set up

Install the library from this repo:

```bash
pip install \
  "git+https://github.com/micha31r/mre-core.git#subdirectory=encryption"
```

With uv, add it to the app's `pyproject.toml` instead:

```toml
[project]
dependencies = ["mre-encryption"]

[tool.uv.sources.mre-encryption]
git = "https://github.com/micha31r/mre-core.git"
subdirectory = "encryption"
```

The services in this repo use `path = "../encryption"` instead.

Create a server key once, and save the result in your secret store:

```bash
python -c "
import base64
from mre_encryption.core import create_key
print(base64.b64encode(create_key().raw_bytes).decode())
"
```

Load it when the app starts:

```python
import base64, os
from mre_encryption.core import Key

server_key = Key(base64.b64decode(os.environ["SERVER_KEY"]))
```

Then write a key store: a class that saves keys in your database. The methods
are described in [`KeyStore`](../lib/workspaces/key_store.py).

## Example

```python
from mre_encryption.workspaces import create_member, unlock_member

# Sign up, then create a workspace and a document.
alice = create_member(key_store, server_key, "user_1", alice_password)
workspace = alice.create_workspace("workspace_1")
document = workspace.create_document("document_1")
encrypted_data = document.encrypt(b"Meeting notes")

# Share everything with one member, and a single document with another.
workspace.share("user_2")
document.share("user_3")

# Log in and read the document.
carol = unlock_member(key_store, server_key, "user_3", carol_password)
data = carol.open_document("document_1").decrypt(encrypted_data)

# Remove a member.
workspace.revoke("user_2")
```

## Sessions

Start a session after a password login, and put the token in a cookie:

```python
from datetime import timedelta
from mre_encryption.workspaces import end_session, open_session

token = alice.start_session(valid_for=timedelta(days=7))
```

Open it at the start of every request, and end it when the member logs out:

```python
member = open_session(key_store, server_key, token)
end_session(key_store, token)
```

`open_session` raises `AccessDeniedError` when the member has to log in again.

- Set the cookie to `Secure`, `HttpOnly` and `SameSite=Lax`, so it is sent only
  over HTTPS and stays hidden from JavaScript.
- Delete expired sessions regularly. They are the key store rows with a holder
  ID that starts with `session:`.

## Best practices

| Best practice                                 | Why                          |
| --------------------------------------------- | ---------------------------- |
| Back up the server key outside the database   | All data depends on it       |
| Keep secrets out of storage and logs          | They open the data           |
| Run create and replace calls in a transaction | Keeps saved keys complete    |
| Let one call change a workspace at a time     | Keeps saved keys complete    |
| Open workspaces and documents per request     | Picks up replaced keys       |
| Check permissions in the app                  | The library trusts the app   |
| Keep at least one member in every workspace   | They hold its only keys      |
| Revoke both workspace and document access     | Each is granted separately   |
| Use permanent, non-private IDs                | IDs are stored as plain text |
| Limit login attempts and use two-factor codes | Slows password guessing      |
| Show one message for every failed login       | Hides which accounts exist   |
| Limit how many logins run at once             | Each one uses 256 MB         |
| Give sessions a short life                    | Limits a stolen token        |
| Ask for the password before changing it       | Stops a stolen session       |

Secrets are `Key.raw_bytes`, `KeyPair.private_key`, passwords, session tokens
and `Member` objects. Turn off variable capture in error trackers, because it
can include them.

`unlock_member` raises `DecryptionError` for a wrong password and
`AccessDeniedError` for an unknown member.

## Replacing keys

Replace a key if it leaks. `replace_key_pair` is also how a member changes their
password.

| Key to replace          | What to call                     |
| ----------------------- | -------------------------------- |
| Password or private key | `member.replace_key_pair`        |
| Workspace key           | `workspace.replace_key`          |
| Document key            | `workspace.replace_document_key` |
| Server key              | `replace_server_key`             |

- If the database may have leaked too, also replace the keys below the leaked
  one: the key pair, then workspace keys, then document keys.
- Pass everything encrypted with a document to `replace_document_key`, and
  save what it returns. Only the new key is kept.
- Pass `replace_server_key` every member ID and key ID exactly as your key store
  saved them. Key IDs include their kind, such as `member:user_1`.
- Start a new session after `replace_key_pair`, because it ends all of the
  member's sessions.
- Restart the app with the new server key after `replace_server_key`.
- If the database transaction fails, open the member again.

## Running the tests

Run these from the `encryption` folder:

```bash
uv sync --group test
uv run pytest
```

`saved_data_version_1.json` stands for data that apps already have. If its test
fails after an update, the update would lock people out of their data.

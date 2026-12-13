import base64, json
from pathlib import Path

from encryption_library.core import Key
from encryption_library.workspaces import unlock_member


# Data saved by version 1 of each format. Keep this file unchanged, because it
# stands for data that apps already have. A new format gets its own file.
SAVED_DATA_PATH = Path(__file__).parent / "saved_data_version_1.json"


def test_saved_data_still_opens(key_store):
    """
    Open data saved earlier, using the real password limits.

    A failure means an update would lock people out of their data.
    """
    saved_data = json.loads(SAVED_DATA_PATH.read_text())

    for member_id, public_key in saved_data["public_keys"].items():
        key_store.save_public_key(member_id, base64.b64decode(public_key))

    for row in saved_data["locked_keys"]:
        locked_key = base64.b64decode(row["locked_key"])
        key_store.save_locked_key(row["key_id"], row["holder_id"], locked_key)

    server_key = Key(base64.b64decode(saved_data["server_key"]))
    encrypted_data = base64.b64decode(saved_data["encrypted_data"])

    # Bob has the workspace, and Carol has only the document.
    for member_id in ("bob", "carol"):
        member = unlock_member(key_store, server_key, member_id, saved_data["password"])
        document = member.open_document("plan")
        assert document.decrypt(encrypted_data) == b"secret plan"

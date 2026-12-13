# Contracts

## Core

Import these from `encryption_library.core`.

### Key

A workspace key, document key, server key or master key.

| Method    | What it does                                         |
| --------- | ---------------------------------------------------- |
| `encrypt` | Encrypts data for one context, such as `document:42` |
| `decrypt` | Decrypts data, using the same context                |

### KeyPair

A member's private key and its matching public key.

| Method    | What it does                       |
| --------- | ---------------------------------- |
| `encrypt` | Encrypts data with the public key  |
| `decrypt` | Decrypts data with the private key |

### Functions

| Function             | What it does                                    |
| -------------------- | ----------------------------------------------- |
| `create_key`         | Creates a random key                            |
| `create_key_pair`    | Creates a random key pair                       |
| `share_key`          | Locks a copy of a key with someone's public key |
| `open_shared_key`    | Opens a locked copy with a key pair             |
| `lock_private_key`   | Locks a private key with a password             |
| `unlock_private_key` | Unlocks it and returns the key pair             |

## Workspaces

Import these from `encryption_library.workspaces`.

### Member

A logged-in user whose private key is unlocked.

| Method             | What it does                                       |
| ------------------ | -------------------------------------------------- |
| `create_workspace` | Creates a workspace that only this member can open |
| `open_workspace`   | Opens a workspace shared with this member          |
| `open_document`    | Opens a document this member has access to         |
| `replace_key_pair` | Replaces the key pair and sets the password        |
| `start_session`    | Returns a token that keeps the member logged in    |

`member_id` says which member it is.

### Workspace

| Method                 | What it does                                       |
| ---------------------- | -------------------------------------------------- |
| `create_document`      | Creates a document in the workspace                |
| `share`                | Gives a member access to every document            |
| `revoke`               | Removes a member's access to the workspace         |
| `replace_key`          | Replaces the workspace key                         |
| `replace_document_key` | Replaces a document's key and re-encrypts its data |

### Document

| Method    | What it does                                        |
| --------- | --------------------------------------------------- |
| `encrypt` | Encrypts the document's data                        |
| `decrypt` | Decrypts the document's data                        |
| `share`   | Gives a member access to only this document         |
| `revoke`  | Removes access that was given to only this document |

### KeyStore

Each app writes this class to save keys in its own database.

| Method                     | What it does                                 |
| -------------------------- | -------------------------------------------- |
| `save_public_key`          | Saves or replaces a member's public key      |
| `load_public_key`          | Returns it, or raises an error if unknown    |
| `save_locked_key`          | Saves or replaces one holder's copy of a key |
| `load_locked_keys`         | Returns every copy of one key, by holder ID  |
| `load_locked_keys_held_by` | Returns every key one holder has, by key ID  |
| `delete_locked_key`        | Deletes one holder's copy of a key           |

### Functions

| Function             | What it does                                 |
| -------------------- | -------------------------------------------- |
| `create_member`      | Signs up a member and returns them logged in |
| `unlock_member`      | Logs in a member with their password         |
| `open_session`       | Returns the member for a session token       |
| `end_session`        | Logs out a session                           |
| `replace_server_key` | Encrypts the key store with a new server key |

## Errors

| Error                | When it is raised                                   |
| -------------------- | --------------------------------------------------- |
| `DecryptionError`    | Wrong key, password or context, or changed data     |
| `AccessDeniedError`  | No access, an unknown member, or an ended session   |
| `AlreadyExistsError` | The ID is already used                              |
| `ValueError`         | A key is malformed, or a key ID is not in the store |

Sharing with an unknown member raises the error from the app's
`load_public_key`.

# Architecture

This library encrypts an app's data before it reaches the database, and lets
users share that data with each other.

This is encryption at rest. The server decrypts data in memory when it needs to,
for example to send it to a language model.

## Main parts

The library has two layers. Apps with users and documents use `workspaces`,
which is built on top of `core`. Services that only need to encrypt data with
one key use `core` directly.

| Layer        | Part        | What it does                                 |
| ------------ | ----------- | -------------------------------------------- |
| `core`       | `Key`       | Encrypts and decrypts data or other keys     |
| `core`       | `KeyPair`   | Holds a member's private key and public key  |
| `workspaces` | `Member`    | A logged-in user, who opens workspaces       |
| `workspaces` | `Workspace` | Creates documents and is shared with members |
| `workspaces` | `Document`  | Encrypts, decrypts and shares one document   |
| `workspaces` | `KeyStore`  | Saves keys in the app's database             |

## What the app does

The library handles the keys. The app:

- writes a `KeyStore` for its own database
- stores the encrypted documents
- checks who may share, revoke or replace keys
- runs create and replace calls in a database transaction
- keeps the server key in a secret store

See [usage](usage.md) for set up and best practices, and
[contracts](contracts.md) for every class and function.

## Keys

Each key opens the next one, and only the last one opens the data. This is
called envelope encryption. The layers make it possible to share one document or
a whole workspace, and to change a password while the documents stay as they
are.

```text
 Password
    |
    v
 Private key            one per member
    |
    v
 Workspace key          one per workspace
    |
    v
 Document key           one per document
    |
    v
 Document
```

- The key store holds only locked keys and public keys.
- A member can log in from any device, because their locked private key is
  stored on the server.
- Lots of small data that is always shared together can be encrypted directly
  with one key.
- Encrypted data is tied to its record by a `context`, such as `document:42`, so
  swapping data between records is detected.

## Opening a document

1. The member's password or session unlocks their private key.
2. The private key opens their copy of the workspace key.
3. The workspace key opens the document key.
4. The document key decrypts the document.

If only the document was shared with them, their private key opens the document
key directly.

## Sessions

Opening a private key with a password is slow on purpose, so it happens once, at
login. The app then starts a session, which works on every request:

```text
 Session token            Private key locked for the session
 in the member's cookie   in the key store
        |                       |
        +-----------+-----------+
                    | opens
                    v
              Private key               in memory for one request
```

The token and the key store each hold one half, so neither can open the private
key alone. This also works when requests reach different copies of the server,
such as on Vercel.

A session ends when it expires, when the member logs out, or when their key pair
is replaced.

## Sharing

Each member has a public key, which locks, and a private key, which opens.
Sharing locks a copy of a key with the other member's public key, which works
even while they are offline.

This is what happens when Alice shares with Bob:

```text
 Alice's private key
        |
        | opens
        v
 Key to share            Bob's public key
        |                       |
        +-----------+-----------+
                    | locks
                    v
            Bob's locked copy           saved in the key store
                    |
                    | opened with Bob's private key
                    v
              The same key              opens the shared data
```

The key that Alice shares decides what Bob can open:

| Action               | Key that is copied | What they can open |
| -------------------- | ------------------ | ------------------ |
| Share a workspace    | Workspace key      | Every document     |
| Share one document   | Document key       | Only that document |

Revoking deletes that member's copy.

## Server key

Each app has one server key, kept outside the database. Everything in the key
store is also encrypted with it. This stops someone with a copy of the database
from guessing passwords, and someone who can change the database from swapping
in their own keys.

Someone who can change the database could still put back an old row, such as a
revoked member's copy, so the app's permission checks matter too.

## Replacing keys

Replacing a key creates a new key and encrypts again whatever the key protects.
Everyone keeps their access.

| Key replaced  | What is encrypted again                                  |
| ------------- | -------------------------------------------------------- |
| Key pair      | The member's private key and their copies of shared keys |
| Workspace key | The workspace's document keys and each member's copy     |
| Document key  | The document and each copy of its key                    |
| Server key    | Everything in the key store                              |

Only replacing a document key encrypts the document itself again. The others
only touch keys.

The app decides when to replace a key, such as after a leak or when a member
changes their password. See [usage](usage.md#replacing-keys) for what to call.

## If something leaks

| What leaks              | What is affected                           |
| ----------------------- | ------------------------------------------ |
| Document key            | That document                              |
| Workspace key           | Every document in the workspace            |
| Password or private key | Everything that member can open            |
| Session token           | The same, until the session ends           |
| Server key              | Nothing by itself                          |
| Database                | IDs and who shares with whom               |
| Running server          | Everything that active members can open    |

A leaked key is only useful with a copy of the database. A password or session
token also works through the app.

## Algorithms

| Purpose                    | Algorithm                 | Library        |
| -------------------------- | ------------------------- | -------------- |
| Encrypt data and keys      | XChaCha20-Poly1305        | `PyNaCl`       |
| Lock a key with a password | Argon2id                  | `PyNaCl`       |
| Share a key                | HPKE, ML-KEM-1024 + P-384 | `cryptography` |

## Quantum protection

Two algorithms are used together to protect shared keys: ML-KEM-1024, which
resists quantum computers, and P-384, which protects against ordinary computers
if a weakness is found in ML-KEM-1024. An attacker has to break both.

Everything else is encrypted with 256-bit keys, which are also considered
quantum-resistant. Encrypted data starts with a version number, so the
algorithms can be replaced later.

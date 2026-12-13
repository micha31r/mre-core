# Usage

## Set up

Run these from the `speech_to_text` folder:

```bash
pip install -e . --group development
psql "$DATABASE_URL" -f database_schema.sql
```

Then set these environment variables:

| Environment variable | Value                                         |
| -------------------- | --------------------------------------------- |
| `DATABASE_URL`       | The Postgres URL, the pooled one on Vercel    |
| `DEEPGRAM_API_KEY`   | A key from the Deepgram console               |
| `ANTHROPIC_API_KEY`  | A key from the Claude Console                 |
| `LLM_MODEL`          | A Claude model, `claude-sonnet-5` if left out |
| `LLM_EFFORT`         | How much it thinks, `medium` if left out      |

`LLM_EFFORT` is `low`, `medium`, `high`, `xhigh` or `max`. A lower effort
returns the text sooner.

Start the service:

```bash
uvicorn speech_to_text.application:app
```

## Deploy to Vercel

Create a Vercel project from this repo, set its root directory to
`speech_to_text` and add the environment variables.

## Example

Sign up, log in and generate a service key:

```bash
curl localhost:8000/v1/signup --json \
  '{"email": "jason@example.com", "password": "a long password"}'

curl localhost:8000/v1/login --json \
  '{"email": "jason@example.com", "password": "a long password"}'

curl localhost:8000/v1/keys/generate --json '{"name": "Website"}' \
  -H "Authorization: Bearer $SESSION_TOKEN"
```

The service key is shown only once. Use it to transcribe each piece of a
recording, then correct all the pieces together:

```bash
curl localhost:8000/v1/transcribe \
  -H "Authorization: Bearer $SERVICE_KEY" \
  -F audio=@piece_1.m4a -F vocabulary=Nguyen -F vocabulary=Kubernetes

curl localhost:8000/v1/correct \
  -H "Authorization: Bearer $SERVICE_KEY" \
  --json '{
    "transcripts": ["um can you send the", "send the invoice to win"],
    "context": {"app": "Gmail", "vocabulary": ["Nguyen", "Kubernetes"]}
  }'
```

The running service lists every request at `/docs`.

## Recording in pieces

A short recording is one piece. Cut a longer one while it is still being
recorded, and transcribe each piece as soon as it is ready. Only the last piece
is then left to transcribe when the person stops speaking.

| Rule                                    | Why                                |
| --------------------------------------- | ---------------------------------- |
| Cut a piece about every five minutes    | Vercel accepts up to 4.5 MB        |
| Make each piece a file that plays alone | Deepgram reads each one separately |
| Start each piece a second or two early  | A word at the cut is whole in one  |
| Keep the transcripts in order           | `/v1/correct` joins them that way  |
| Keep them until the text is back        | The service stores nothing         |

The LLM removes the words that two pieces share.

One `/v1/correct` request takes up to 50,000 characters, about an hour of
English speech. For more, send the rest in another request, with the end of the
corrected text as `text_before_cursor`.

## Context

Context is what lets the LLM spell names correctly and match the writing around
the cursor. Every field is optional:

| Field                | What to send                                         |
| -------------------- | ---------------------------------------------------- |
| `app`                | The app or website, such as `Gmail`                  |
| `text_before_cursor` | The text just before the cursor                      |
| `selected_text`      | The text that the result will replace                |
| `text_after_cursor`  | The text just after the cursor                       |
| `screen_text`        | Other text on screen, such as the conversation       |
| `vocabulary`         | Names and unusual terms, including the person's name |

| Rule                                       | Detail                        |
| ------------------------------------------ | ----------------------------- |
| Each text holds up to 20,000 characters    | Send the part near the cursor |
| `vocabulary` holds up to 500 terms         | Up to 100 characters each     |
| Deepgram uses the first 500 bytes of terms | Put important terms first     |
| The result has no spaces around it         | The app adds them if needed   |

Deepgram receives the audio and `vocabulary`. The LLM receives the transcripts
and all of the context. The service stores none of it.

## Errors

| Status | Meaning                                                |
| ------ | ------------------------------------------------------ |
| `401`  | The service key is wrong                               |
| `422`  | The audio could not be read, or another input is wrong |
| `502`  | Deepgram or the LLM failed, so send the request again  |

If `/v1/correct` keeps failing, show the transcripts as they are, so nothing
that was said is lost.

## Running the tests

Run these from the `speech_to_text` folder, with any Postgres database:

```bash
pip install -e . --group development
TEST_DATABASE_URL="postgresql://localhost/postgres" pytest
```

The tests create a schema named `speech_to_text_test`, and delete it afterwards.
They replace Deepgram and the LLM with stand-ins, so they need no API keys.

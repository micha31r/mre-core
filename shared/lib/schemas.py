from typing import Annotated

from pydantic import BaseModel, Field


# Postgres cannot store a null character in text.
Text = Annotated[str, Field(pattern=r"^[^\x00]*$")]
Name = Annotated[Text, Field(min_length=1)]


class LogInRequest(BaseModel):
    email: Text
    password: Text


class SignUpRequest(BaseModel):
    email: str = Field(pattern=r"^[^@\s\x00]+@[^@\s\x00]+$", max_length=254)
    password: Text = Field(min_length=12)


class CreatedSession(BaseModel):
    session_token: str

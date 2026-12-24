from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def report_bad_input(request: Request, error: RequestValidationError) -> JSONResponse:
    """
    Return where the input is wrong and why, without the input itself. It can hold
    a password or private details.
    """
    problems = []

    for problem in error.errors():
        location_and_reason = {
            "loc": problem["loc"],
            "msg": problem["msg"],
        }
        problems.append(location_and_reason)

    return JSONResponse({"detail": problems}, status_code=422)

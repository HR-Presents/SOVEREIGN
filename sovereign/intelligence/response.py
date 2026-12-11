"""Strict response validation for local inference."""

import json
import math


MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class InferenceResponseError(ValueError):
    """Invalid or incomplete inference response."""


def unique_object(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise InferenceResponseError(
                "Duplicate JSON key."
            )

        result[key] = value

    return result


def reject_constant(value):
    raise InferenceResponseError(
        "Non-finite JSON constant."
    )


def finite_float(value):
    result = float(value)

    if not math.isfinite(result):
        raise InferenceResponseError(
            "Non-finite JSON number."
        )

    return result


def decode_object(raw, *, limit=MAX_RESPONSE_BYTES):

    if not isinstance(raw, bytes):
        raise InferenceResponseError(
            "Expected response bytes."
        )

    if type(limit) is not int or limit <= 0:
        raise ValueError("Invalid response limit.")

    if not raw or len(raw) > limit:
        raise InferenceResponseError(
            "Invalid response size."
        )

    try:
        result = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
            parse_float=finite_float,
        )

    except (ValueError, UnicodeError, RecursionError) as error:
        raise InferenceResponseError(
            "Invalid JSON response."
        ) from error

    if not isinstance(result, dict):
        raise InferenceResponseError(
            "Expected JSON object."
        )

    return result


def read_object(response, *, limit=MAX_RESPONSE_BYTES):

    if type(limit) is not int or limit <= 0:
        raise ValueError("Invalid response limit.")

    raw = response.read(limit + 1)

    return decode_object(raw, limit=limit)


def completed_content(result):

    if not isinstance(result, dict):
        raise InferenceResponseError(
            "Invalid response object."
        )

    if "error" in result:
        raise InferenceResponseError(
            "Inference provider reported an error."
        )

    if (
        result.get("done") is not True
        or result.get("done_reason") != "stop"
    ):
        raise InferenceResponseError(
            "Incomplete inference response."
        )

    message = result.get("message")

    if not isinstance(message, dict):
        raise InferenceResponseError(
            "Missing inference message."
        )

    content = message.get("content")

    if not isinstance(content, str) or not content.strip():
        raise InferenceResponseError(
            "Missing inference content."
        )

    return content

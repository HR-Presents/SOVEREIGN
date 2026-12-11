"""Bounded and validated local inference streams."""

from sovereign.intelligence.response import (
    decode_object,
    InferenceResponseError,
)

MAX_EVENT_BYTES = 65536
MAX_STREAM_BYTES = 2 * 1024 * 1024
MAX_STREAM_EVENTS = 8192


def iter_events(
    response,
    *,
    event_limit=MAX_EVENT_BYTES,
    total_limit=MAX_STREAM_BYTES,
    event_count_limit=MAX_STREAM_EVENTS,
):
    for limit in (
        event_limit,
        total_limit,
        event_count_limit,
    ):
        if type(limit) is not int or limit <= 0:
            raise ValueError("Invalid stream limit.")

    total = 0
    count = 0

    while True:
        remaining = total_limit - total

        line = response.readline(
            min(event_limit, remaining) + 1
        )

        if not isinstance(line, bytes):
            raise InferenceResponseError(
                "Invalid stream data."
            )

        if not line:
            raise InferenceResponseError(
                "Incomplete inference stream."
            )

        total += len(line)
        count += 1

        if len(line) > event_limit:
            raise InferenceResponseError(
                "Stream event limit exceeded."
            )

        if total > total_limit:
            raise InferenceResponseError(
                "Stream byte budget exceeded."
            )

        if count > event_count_limit:
            raise InferenceResponseError(
                "Stream event budget exceeded."
            )

        if not line.strip():
            continue

        event = decode_object(
            line,
            limit=event_limit,
        )

        if "error" in event:
            raise InferenceResponseError(
                "Inference provider reported an error."
            )

        done = event.get("done")

        if type(done) is not bool:
            raise InferenceResponseError(
                "Invalid stream completion flag."
            )

        message = event.get("message")

        if not isinstance(message, dict):
            raise InferenceResponseError(
                "Invalid stream message."
            )

        content = message.get("content")

        if not isinstance(content, str):
            raise InferenceResponseError(
                "Invalid stream content."
            )

        if done and event.get("done_reason") != "stop":
            raise InferenceResponseError(
                "Inference stream did not finish normally."
            )

        yield event

        if done:
            return

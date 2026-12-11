"""Central CPU-only local inference configuration."""

from copy import deepcopy
from os import environ, cpu_count

import psutil

PROFILE_ENV = "SOVEREIGN_INFERENCE_PROFILE"
PRIMARY_MODEL = "qwen3.5:2b"

LIMITS = {
    "conversation": (2048, 192),
    "planning": (2048, 256),
    "browser_planning": (4096, 128),
    "documents": (4096, 1536),
    "research": (4096, 128),
    "engineering": (8192, 3072),
}


def get_inference_profile():
    profile = environ.get(
        PROFILE_ENV, "compatibility"
    ).strip().lower()

    if profile != "compatibility":
        raise ValueError(
            "SOVEREIGN supports CPU-only inference."
        )

    return "compatibility"


def get_cpu_threads():
    """Reserve CPU capacity for Windows and other services."""
    physical = psutil.cpu_count(logical=False)
    logical = cpu_count() or 1

    cores = physical if physical and physical > 0 else max(1, logical // 2)
    cores = min(cores, logical)

    return max(1, min(12, (cores * 3) // 4))


def get_context_limit():
    """Select a conservative context ceiling from system memory."""
    memory = psutil.virtual_memory()
    gib = 1024 ** 3

    if memory.total < 7 * gib or memory.available < 3 * gib:
        return 2048

    if memory.total < 15 * gib or memory.available < 6 * gib:
        return 4096

    return 8192


def prepare_payload(payload):
    if not isinstance(payload, dict):
        raise TypeError("Invalid payload.")

    get_inference_profile()

    result = deepcopy(payload)
    options = result.setdefault("options", {})

    if not isinstance(options, dict):
        raise TypeError("Invalid inference options.")

    result["model"] = PRIMARY_MODEL

    options["num_gpu"] = 0
    options["num_thread"] = get_cpu_threads()

    return result


def validate_token_budget(context, tokens):
    """Preserve input capacity without silently truncating output."""
    if type(context) is not int or context <= 0:
        raise ValueError("Invalid context size.")

    if type(tokens) is not int or tokens <= 0:
        raise ValueError("Invalid generation budget.")

    if tokens > context // 2:
        raise RuntimeError(
            "Insufficient inference context for this workload. "
            "Close unused applications and retry."
        )


def apply_client_policy(payload, workload):
    if workload not in LIMITS:
        raise ValueError("Unknown workload.")

    result = prepare_payload(payload)

    context, tokens = LIMITS[workload]
    context = min(context, get_context_limit())

    validate_token_budget(context, tokens)

    result["keep_alive"] = "30m"

    result["options"].update({
        "num_ctx": context,
        "num_predict": tokens,
    })

    return result


def apply_specialized_policy(payload):
    """Enforce CPU inference while preserving workload limits."""
    result = prepare_payload(payload)
    options = result["options"]

    if "num_ctx" in options:
        context = options["num_ctx"]

        if type(context) is not int or context <= 0:
            raise ValueError("Invalid context size.")

        options["num_ctx"] = min(context, get_context_limit())

        if "num_predict" in options:
            validate_token_budget(
                options["num_ctx"],
                options["num_predict"],
            )

    return result


def get_primary_model():
    get_inference_profile()
    return PRIMARY_MODEL

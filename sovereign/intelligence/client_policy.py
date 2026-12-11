"""Central local inference configuration."""

from copy import deepcopy
from os import environ

PROFILE_ENV = "SOVEREIGN_INFERENCE_PROFILE"

LIMITS = {
    "conversation": (2048, 192),
    "planning": (2048, 256),
    "browser_planning": (4096, 128),
    "documents": (4096, 1536),
    "research": (4096, 128),
    "engineering": (8192, 3072),
}

ACCELERATED_LIMITS = {
    "conversation": (4096, 512),
    "planning": (4096, 512),
    "browser_planning": (4096, 256),
    "documents": (4096, 1536),
    "research": (4096, 256),
    "engineering": (8192, 3072),
}


def get_inference_profile():
    profile = environ.get(
        PROFILE_ENV, "compatibility"
    ).strip().lower()

    if profile not in {
        "compatibility",
        "accelerated",
    }:
        raise ValueError(
            "Unknown SOVEREIGN inference profile."
        )

    return profile


def apply_client_policy(payload, workload):
    if not isinstance(payload, dict):
        raise TypeError("Invalid payload.")

    if workload not in LIMITS:
        raise ValueError("Unknown workload.")

    result = deepcopy(payload)
    profile = get_inference_profile()

    options = result.setdefault("options", {})

    if not isinstance(options, dict):
        raise TypeError("Invalid inference options.")

    if profile == "compatibility":
        context, tokens = LIMITS[workload]

        result["model"] = "qwen3.5:2b"
        result["keep_alive"] = "30m"

        options.update({
            "num_gpu": 0,
            "num_thread": 6,
            "num_ctx": context,
            "num_predict": tokens,
        })

    else:
        context, tokens = ACCELERATED_LIMITS[workload]

        result["model"] = "qwen3.5:4b"
        result["keep_alive"] = "5m"

        # Allow Ollama to manage hardware placement.
        options.pop("num_gpu", None)
        options.pop("num_thread", None)

        options.update({
            "num_ctx": context,
            "num_predict": tokens,
        })

    return result


def apply_specialized_policy(payload):
    """Preserve specialized limits and apply hardware profile."""
    if not isinstance(payload, dict):
        raise TypeError("Invalid payload.")

    result = deepcopy(payload)
    profile = get_inference_profile()

    options = result.setdefault("options", {})

    if not isinstance(options, dict):
        raise TypeError("Invalid inference options.")

    if profile == "accelerated":
        result["model"] = "qwen3.5:4b"
        result["keep_alive"] = "5m"
        options.pop("num_gpu", None)
        options.pop("num_thread", None)

    return result


def get_primary_model():
    """Return the model selected by the inference policy."""
    return apply_client_policy({}, "conversation")["model"]

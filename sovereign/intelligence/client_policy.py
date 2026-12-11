from copy import deepcopy

LIMITS = {
    "conversation": (2048, 192),
    "planning": (2048, 256),
    "browser_planning": (4096, 128),
    "documents": (4096, 1536),
    "research": (4096, 128),
    "engineering": (8192, 3072),
}

def apply_client_policy(payload, workload):
    if not isinstance(payload, dict):
        raise TypeError("Invalid payload.")

    if workload not in LIMITS:
        raise ValueError("Unknown workload.")

    result = deepcopy(payload)
    context, tokens = LIMITS[workload]

    result["model"] = "qwen3.5:2b"
    result["keep_alive"] = "30m"

    result.setdefault("options", {}).update({
        "num_gpu": 0,
        "num_thread": 6,
        "num_ctx": context,
        "num_predict": tokens,
    })

    return result

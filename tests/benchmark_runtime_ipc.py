"""Measure real local Qwen responses over the desktop IPC contract."""

from time import perf_counter

from tests.test_ipc import PipeContractTests


def main():
    fixture = PipeContractTests()
    fixture.setUp()
    try:
        started = perf_counter()
        with fixture.worker() as client:
            health = client.request("runtime.health")["result"]
            print(f"Worker start to health reply: {perf_counter() - started:.3f} s")
            print(f"Logical processors: {health['logical_processors']}")
            inventory = client.turn("models")["models"]
            if inventory["ollama"]["status"] != "installed":
                raise SystemExit(f"Local Ollama model unavailable: {inventory['ollama']['name']}")

            for turn in range(1, 4):
                started = perf_counter()
                identifier = client.start("chat", text="What is 2 plus 2? Answer in one sentence.")
                first = client.event("chat.delta", identifier)
                first_elapsed = perf_counter() - started
                result = client.event("turn.finished", identifier)
                completed_elapsed = perf_counter() - started
                remaining = [
                    event["data"]["text"] for event in client.events
                    if event["turn_id"] == identifier and event["event"] == "chat.delta"
                ]
                answer = (first["text"] + "".join(remaining)).strip()
                if result["status"] != "completed" or not ("4" in answer or "four" in answer.lower()):
                    raise SystemExit(f"Turn {turn} did not return the expected answer.")
                print(f"Turn {turn}: first delta {first_elapsed:.3f} s, completed {completed_elapsed:.3f} s")
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    main()

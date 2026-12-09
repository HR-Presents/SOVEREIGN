import json

from sovereign.agent.executor import AutonomousAgent


from sovereign.agent.policy import (
    authorize_plan,
    authorize_action
)


def approve_plan(plan):
    return authorize_plan(plan)


def approve_action(name, arguments):
    return authorize_action(name, arguments)


def main():

    agent = AutonomousAgent()

    print("\nSOVEREIGN AUTONOMOUS ENGINE")
    print("HR-Presents | Local development runtime")
    print("Type /exit to close.")

    while True:

        try:

            instruction = input(
                "\nTASK > "
            ).strip()

            if instruction == "/exit":
                break

            if not instruction:
                continue

            print("\n[AGENT] Planning...", flush=True)

            result = agent.run(
                instruction,
                approve_plan=approve_plan,
                approve=approve_action,
            )

            print("\n=== TASK RESULT ===")
            print(json.dumps(result, indent=2))

        except KeyboardInterrupt:
            print("\n[INTERRUPTED]")
            break

        except EOFError:
            break


if __name__ == "__main__":
    main()

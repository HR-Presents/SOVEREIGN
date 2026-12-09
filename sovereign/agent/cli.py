import json

from sovereign.agent.executor import AutonomousAgent


from sovereign.agent.scope import (
    authorize_scope,
    resolve_scope,
)


def scoped_callbacks(instruction):
    expected = resolve_scope(instruction)

    def approve_plan(plan):
        return authorize_scope(instruction, plan)

    def approve_action(name, arguments):
        return expected is not None and any(
            step["tool"] == name
            and step["arguments"] == arguments
            for step in expected
        )

    return approve_plan, approve_action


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

            approve_plan, approve_action = scoped_callbacks(
                instruction
            )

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

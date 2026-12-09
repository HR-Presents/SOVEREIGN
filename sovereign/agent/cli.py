import json

from sovereign.agent.executor import AutonomousAgent


def approve_plan(plan):

    print("\n=== PROPOSED TASK PLAN ===")

    print(json.dumps(plan, indent=2))

    return input(
        "\nType APPROVE PLAN to authorize: "
    ).strip() == "APPROVE PLAN"


def approve_action(name, arguments):

    print("\n=== ACTION APPROVAL ===")

    print("Tool:", name)
    print("Arguments:", json.dumps(arguments))

    return input(
        "Type APPROVE ACTION to authorize: "
    ).strip() == "APPROVE ACTION"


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

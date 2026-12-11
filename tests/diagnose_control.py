import json

from sovereign.desktop.service import DesktopService


service = DesktopService()

print("SOVEREIGN | Native Desktop Engine")
print("Type /exit to close.")

while True:

    try:
        message = input("\nDESKTOP > ").strip()

        if message == "/exit":
            break

        result = service.execute(message)

        if result is None:
            print("Unsupported desktop instruction.")
        else:
            print(json.dumps(result, indent=2))

    except (KeyboardInterrupt, EOFError):
        break

    except Exception as error:
        print(f"[ERROR] {type(error).__name__}: {error}")

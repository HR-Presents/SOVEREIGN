from sovereign.agent.policy import (
    parse_desktop_command,
    authorize_action
)

from sovereign.desktop.applications import ApplicationLauncher
from sovereign.desktop.controller import WindowController


class DesktopService:

    def execute(self, message):

        command = parse_desktop_command(message)

        if command is None:
            return None

        operation, app = command

        if operation == "open":

            if not authorize_action(
                "open_app", {"app": app}
            ):
                raise PermissionError("Action denied.")

            return ApplicationLauncher().launch(app)

        arguments = {
            "app": app,
            "operation": operation
        }

        if not authorize_action(
            "control_window", arguments
        ):
            raise PermissionError("Action denied.")

        return WindowController().execute(**arguments)

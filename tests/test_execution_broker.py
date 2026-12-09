import unittest

from unittest.mock import patch

from sovereign.engineering.sandbox import ExecutionBroker


class ExecutionBrokerTests(unittest.TestCase):

    def setUp(self):

        with patch(
            "sovereign.engineering.sandbox.shutil.which",
            return_value="docker.exe"
        ):
            self.broker = ExecutionBroker()

    def test_network_disabled(self):

        command = self.broker.command("test")

        self.assertEqual(
            command[command.index("--network") + 1],
            "none"
        )

    def test_non_root(self):

        command = self.broker.command("test")

        self.assertEqual(
            command[command.index("--user") + 1],
            "65534:65534"
        )

    def test_read_only(self):

        self.assertIn(
            "--read-only",
            self.broker.command("test")
        )

    def test_no_host_mounts(self):

        command = self.broker.command("test")

        for argument in (
            "--mount",
            "--volume",
            "-v",
            "--privileged"
        ):
            self.assertNotIn(argument, command)

    def test_image_pinned(self):

        self.assertIn(
            "@sha256:",
            self.broker.IMAGE
        )

    def test_no_automatic_pull(self):

        command = self.broker.command("test")

        self.assertEqual(
            command[command.index("--pull") + 1],
            "never"
        )

    def test_empty_input_denied(self):

        with self.assertRaises(ValueError):
            self.broker.execute("")

    def test_oversized_input_denied(self):

        with self.assertRaises(ValueError):
            self.broker.execute("x" * 60001)

    def test_resource_limits(self):

        command = self.broker.command("test")

        for argument in (
            "--memory",
            "--cpus",
            "--pids-limit",
            "--ulimit"
        ):
            self.assertIn(argument, command)


if __name__ == "__main__":
    unittest.main()

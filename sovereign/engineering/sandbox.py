import os
import shutil
import subprocess
import threading
import uuid

from time import perf_counter


class ExecutionBroker:

    IMAGE = (
        "python@sha256:"
        "5b5fe805d367f8f5a359ded6ab2652b7f"
        "9a206453ee6ee789c0045ba6ec15016"
    )

    MAX_INPUT = 60000
    MAX_OUTPUT = 32768
    TIMEOUT = 20

    def __init__(self):

        self.docker = shutil.which("docker.exe") or shutil.which("docker")

        if not self.docker:
            raise RuntimeError("Docker CLI unavailable.")

    def environment(self):

        env = os.environ.copy()

        for key in (
            "DOCKER_HOST",
            "DOCKER_CONTEXT",
            "DOCKER_TLS_VERIFY",
            "DOCKER_CERT_PATH",
            "DOCKER_API_VERSION"
        ):
            env.pop(key, None)

        return env

    def command(self, name):

        return [
            self.docker,
            "--context", "desktop-linux",
            "run",
            "--rm",
            "--interactive",
            "--name", name,
            "--pull", "never",
            "--network", "none",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges=true",
            "--user", "65534:65534",
            "--memory", "256m",
            "--memory-swap", "256m",
            "--cpus", "1",
            "--pids-limit", "32",
            "--ulimit", "nofile=128:128",
            "--ulimit", "core=0:0",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=32m",
            "--log-driver", "none",
            self.IMAGE,
            "python", "-I", "-B", "-"
        ]

    def cleanup(self, name):

        try:

            result = subprocess.run(
                [
                    self.docker,
                    "--context", "desktop-linux",
                    "rm", "-f", name
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                shell=False,
                env=self.environment()
            )

            return result.returncode == 0

        except (OSError, subprocess.TimeoutExpired):
            return False

    def execute(self, code):

        if not isinstance(code, str) or not code.strip():
            raise ValueError("Invalid execution input.")

        payload = code.encode("utf-8")

        if len(payload) > self.MAX_INPUT:
            raise ValueError("Execution input exceeds limit.")

        name = "sovereign-test-" + uuid.uuid4().hex

        started = perf_counter()

        process = subprocess.Popen(
            self.command(name),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            env=self.environment()
        )

        stdout = bytearray()
        stderr = bytearray()

        overflow = threading.Event()

        def read_output(stream, buffer):

            try:
                while True:

                    chunk = stream.read(4096)

                    if not chunk:
                        break

                    remaining = self.MAX_OUTPUT - len(buffer)

                    buffer.extend(chunk[:max(0, remaining)])

                    if len(chunk) > remaining:
                        overflow.set()

            except OSError:
                pass

        def write_input():

            try:
                process.stdin.write(payload)
                process.stdin.flush()
            except (OSError, BrokenPipeError):
                pass
            finally:
                process.stdin.close()

        threads = [
            threading.Thread(
                target=read_output,
                args=(process.stdout, stdout),
                daemon=True
            ),
            threading.Thread(
                target=read_output,
                args=(process.stderr, stderr),
                daemon=True
            ),
            threading.Thread(
                target=write_input,
                daemon=True
            )
        ]

        status = "failed"
        cleanup_confirmed = None

        try:

            for thread in threads:
                thread.start()

            while process.poll() is None:

                if overflow.wait(0.05):
                    status = "output_limit"
                    break

                if perf_counter() - started > self.TIMEOUT:
                    status = "timeout"
                    break

            else:
                status = (
                    "completed"
                    if process.returncode == 0
                    else "failed"
                )

        finally:

            if process.poll() is None:

                cleanup_confirmed = self.cleanup(name)

                process.kill()
                process.wait(timeout=5)

            for thread in threads:
                thread.join(timeout=2)

            process.stdout.close()
            process.stderr.close()

        if overflow.is_set():
            status = "output_limit"

        return {
            "status": status,
            "returncode": process.returncode,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
            "elapsed_seconds": round(
                perf_counter() - started, 3
            ),
            "container": name,
            "forced_cleanup_confirmed": cleanup_confirmed,
            "image": self.IMAGE
        }

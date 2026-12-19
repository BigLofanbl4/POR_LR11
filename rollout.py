"""Run on the single-node lab11 Swarm in GitHub Actions."""
import os
import subprocess
import sys
import time
from urllib.request import urlopen

SERVICE = "lab11_web"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=20).strip()


def tasks():
    return docker("service", "ps", SERVICE, "--filter", "desired-state=running",
                  "--format", "{{.Name}} {{.Image}} {{.CurrentState}}")


def complete(rows, version):
    lines = rows.splitlines()
    return len(lines) == 3 and all(f" lab11:{version} Running " in s for s in lines)


def probe():
    try:
        with urlopen("http://127.0.0.1:8080/", timeout=2) as response:
            if response.status == 200:
                return response.read().decode().strip()
    except (OSError, ValueError) as error:
        print("HTTP error:", error)
    return "ERROR"


def ready():
    for _ in range(90):
        rows = tasks()
        if complete(rows, "v1") and probe() == "v1":
            print(rows, "\nHTTP 200 v1")
            return
        time.sleep(1)
    raise SystemExit("v1 did not become ready")


def update():
    start = time.monotonic()
    docker("service", "update", "--detach=true", "--no-resolve-image",
           "--image", "lab11:v2", SERVICE)
    checks = errors = 0
    while time.monotonic() - start < 150:
        state = docker("service", "inspect", "-f", "{{.UpdateStatus.State}}", SERVICE)
        rows = tasks()
        value = probe()
        checks += 1
        errors += value not in ("v1", "v2")
        elapsed = time.monotonic() - start
        print(f"{elapsed:.1f}s {state}\n{rows}\nGET / -> {value}")
        if state == "completed":
            if not complete(rows, "v2") or value != "v2":
                raise SystemExit("Final v2 check failed")
            batch = os.getenv("PARALLELISM", "2")
            result = (f"parallelism={batch} | time={elapsed:.1f} s | "
                      f"checks={checks} | errors={errors} | v2=3/3")
            print(result)
            if "GITHUB_STEP_SUMMARY" in os.environ:
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
                    print("### Swarm x" + batch, "\n\n", result, file=out)
            if errors:
                raise SystemExit("Smoke test failed")
            print("Smoke test passed")
            return
        if state != "updating":
            raise SystemExit(f"Update failed: {state}")
        time.sleep(1)
    raise SystemExit("Update timed out")


if __name__ == "__main__":
    {"ready": ready, "update": update}[sys.argv[1]]()

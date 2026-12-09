"""Exercise live browser workflows in an isolated SQLite workspace."""
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ready(url, process, deadline=20):
    end = time.monotonic() + deadline
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError(f"Service exited before {url} became available.")
        try:
            with opener.open(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"Timed out connecting to {url}.")


def main():
    with tempfile.TemporaryDirectory() as directory:
        env = {**os.environ, "SPECIMENFLOW_DB": str(Path(directory) / "browser.db"),
               "SPECIMENFLOW_SECRET": secrets.token_urlsafe(48),
               "SPECIMENFLOW_TEST_PYTHON": sys.executable,
               "SPECIMENFLOW_DEMO_PASSWORD": secrets.token_urlsafe(20)}
        for command in ["migrate", "seed_demo"]:
            subprocess.run([sys.executable, "manage.py", command], check=True, cwd=ROOT, env=env)
        artifact = str(Path(directory) / "models.joblib")
        env.update(SPECIMENFLOW_MODEL=artifact, OMP_NUM_THREADS="2")
        subprocess.run([sys.executable, "train.py", "--model", artifact, "--report",
                        str(Path(directory) / "model-report.json")], cwd=ROOT / "intelligence", env=env, check=True)
        model = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", "8091"],
                                 cwd=ROOT / "intelligence", env=env)
        backend = subprocess.Popen([sys.executable, "-m", "uvicorn", "logistics.asgi:application",
                                    "--port", "8090"], cwd=ROOT, env=env)
        frontend = subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
                                     "--port", "5190"], cwd=ROOT / "web", env=env)
        try:
            ready("http://127.0.0.1:8091/health", model)
            ready("http://127.0.0.1:8090/api/health", backend)
            ready("http://127.0.0.1:5190", frontend)
            subprocess.run(["node", "node_modules/playwright/cli.js", "test"], cwd=ROOT / "web",
                           env=env, check=True)
            snapshot = os.environ.get("SPECIMENFLOW_BROWSER_EXPORT")
            if snapshot:
                subprocess.run([sys.executable, "manage.py", "seed_analytics_history"], cwd=ROOT, env=env, check=True)
                subprocess.run([sys.executable, "manage.py", "export_analytics", "synthetic-lab", snapshot],
                               cwd=ROOT, env=env, check=True)
        finally:
            for process in [frontend, backend, model]:
                process.terminate()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()

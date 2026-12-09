"""Configure and launch the Windows-compatible local workspace."""
import argparse
import getpass
import json
import os
import secrets
import subprocess
import sys
import webbrowser
from pathlib import Path

from browser_test import ready

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".local-settings.json"


def setup():
    if CONFIG.is_file():
        values = json.loads(CONFIG.read_text(encoding="utf-8"))
    else:
        values = {"SPECIMENFLOW_SECRET": secrets.token_urlsafe(48)}
        CONFIG.write_text(json.dumps(values), encoding="utf-8")
    env = {**os.environ, **values}
    subprocess.run([sys.executable, "manage.py", "migrate"], cwd=ROOT, env=env, check=True)
    if not env.get("SPECIMENFLOW_DEMO_PASSWORD"):
        env["SPECIMENFLOW_DEMO_PASSWORD"] = getpass.getpass("Demo account password (14–128 characters): ")
    subprocess.run([sys.executable, "manage.py", "seed_demo"], cwd=ROOT, env=env, check=True)
    env.setdefault("OMP_NUM_THREADS", "2")
    subprocess.run([sys.executable, "train.py"], cwd=ROOT / "intelligence", env=env, check=True)


def start():
    if not CONFIG.is_file():
        raise SystemExit("Run setup_windows.bat or scripts/local.py setup first.")
    env = {**os.environ, **json.loads(CONFIG.read_text(encoding="utf-8"))}
    services = []
    try:
        model = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--port", "8091"],
                                 cwd=ROOT / "intelligence", env=env)
        services.append(model)
        ready("http://127.0.0.1:8091/health", model)
        backend = subprocess.Popen([sys.executable, "-m", "uvicorn", "logistics.asgi:application", "--port", "8090"], env=env, cwd=ROOT)
        services.append(backend)
        ready("http://127.0.0.1:8090/api/health", backend)
        frontend = subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1"], cwd=ROOT / "web", env=env)
        services.append(frontend)
        url = "http://127.0.0.1:5190"
        ready(url, frontend)
        print(f"Open {url}. Press Ctrl+C in this window to stop the app.", flush=True)
        webbrowser.open(url)
        frontend.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(services):
            if process.poll() is not None:
                continue
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["setup", "start", "seed-history"])
    command = parser.parse_args().command
    if command == "setup":
        setup()
    elif command == "seed-history":
        if not CONFIG.is_file():
            raise SystemExit("Run setup_windows.bat or scripts/local.py setup first.")
        env = {**os.environ, **json.loads(CONFIG.read_text(encoding="utf-8"))}
        subprocess.run([sys.executable, "manage.py", "seed_analytics_history"], cwd=ROOT, env=env, check=True)
    else:
        start()

"""
run.py – Start the AI-HAS backend and frontend together.

Usage (from the ai-has/ project root):
    python run.py                   # real backend + frontend
    python run.py --mock            # frontend mock mode only (no backend needed)
    python run.py --mock --no-open  # same, without opening the browser

Both servers print to the same terminal. Press Ctrl+C once to stop both.
"""

import argparse
import os
import signal
import subprocess
import sys
import time
import threading
import webbrowser

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR  = os.path.join(PROJECT_ROOT, "backend")
FRONTEND_APP = os.path.join(PROJECT_ROOT, "frontend", "app.py")


def _prefix_stream(stream, prefix: str):
    """Read lines from a process stream and print them with a prefix."""
    try:
        for line in iter(stream.readline, b""):
            sys.stdout.write(f"{prefix} {line.decode(errors='replace')}")
            sys.stdout.flush()
    except Exception:
        pass


def start_backend(env: dict) -> subprocess.Popen:
    print("\n🗄️  Starting backend & Dark Emerald UI (http://localhost:8000) …\n")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--reload",
         "--host", "0.0.0.0", "--port", "8000"],
        cwd=BACKEND_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    threading.Thread(target=_prefix_stream,
                     args=(proc.stdout, "[backend]"),
                     daemon=True).start()
    return proc


def start_frontend(env: dict) -> subprocess.Popen:
    print("\n🌐  Starting Streamlit portal (http://localhost:8501) …\n")
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", FRONTEND_APP,
         "--server.port", "8501", "--server.headless", "true"],
        cwd=PROJECT_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    threading.Thread(target=_prefix_stream,
                     args=(proc.stdout, "[frontend]"),
                     daemon=True).start()
    return proc


def main():
    parser = argparse.ArgumentParser(description="Run AI-HAS (backend + frontend)")
    parser.add_argument("--mock",    action="store_true",
                        help="Run frontend in mock mode (no backend started)")
    parser.add_argument("--no-open", action="store_true",
                        help="Do not open the browser automatically")
    args = parser.parse_args()

    # Build environment for child processes
    env = os.environ.copy()

    if args.mock:
        env["USE_MOCK"] = "true"
        print("\n🔧  MOCK MODE — no backend will be started.")
        print("    The frontend uses fake data from frontend/mock_data.py.\n")
        procs = [start_frontend(env)]
    else:
        env["USE_MOCK"]      = "false"
        env["BACKEND_URL"]   = os.environ.get("BACKEND_URL", "http://localhost:8000")

        backend  = start_backend(env)
        print("[run.py] Waiting 2 s for server to be ready …")
        time.sleep(2)
        frontend = start_frontend(env)
        procs    = [backend, frontend]

        if not args.no_open:
            webbrowser.open("http://localhost:8501")

    print("\n✅  All processes started.")
    print("    🏢  AI-HAS Helpdesk Portal → http://localhost:8501   (Main Menu & Chat)")
    print("    📊  IT Support Dashboard   → http://localhost:8000/dashboard")
    if not args.mock:
        print("    📖  Backend API Docs       → http://localhost:8000/docs")
    print("\n    Press Ctrl+C to stop everything.\n")

    # Wait and handle Ctrl+C
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n\n🛑  Shutting down …")
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        # Give them a moment then force-kill
        time.sleep(1)
        for p in procs:
            if p.poll() is None:
                p.kill()
        print("👋  Done.")


if __name__ == "__main__":
    main()

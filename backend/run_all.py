"""Launch the main AIPG FastAPI gateway and all four independent A2A agent microservices."""

import signal
import subprocess
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PYTHON_EXE = sys.executable

SERVICES = [
    ("fraud-detection-agent", "app.agents.fraud_agent.server:app", 8101),
    ("risk-assessment-agent", "app.agents.risk_agent.server:app", 8102),
    ("account-verification-agent", "app.agents.account_agent.server:app", 8103),
    ("compliance-agent", "app.agents.compliance_agent.server:app", 8104),
    ("aipg-api-gateway", "app.main:app", 8000),
]


def main() -> None:
    procs = []
    try:
        for name, target, port in SERVICES:
            cmd = [
                PYTHON_EXE,
                "-m",
                "uvicorn",
                target,
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ]
            print(f"[AIPG] Starting {name} on http://127.0.0.1:{port} ...")
            proc = subprocess.Popen(cmd, cwd=str(BACKEND_DIR))
            procs.append((name, proc))

        while True:
            time.sleep(1)
            for name, proc in procs:
                ret = proc.poll()
                if ret is not None:
                    raise RuntimeError(f"Service '{name}' exited unexpectedly with code {ret}")
    except KeyboardInterrupt:
        print("\n[AIPG] Shutting down all services...")
    finally:
        for _, proc in procs:
            if proc.poll() is None:
                proc.terminate()
        for _, proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.default_int_handler)
    main()

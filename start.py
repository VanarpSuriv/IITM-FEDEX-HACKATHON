"""Install missing dependencies, build the console and run the local API."""

import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

root = Path(__file__).resolve().parent
web = root / "apps/web"
env = root / ".venv"
python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")


def run(*args, cwd=root):
    subprocess.run(args, cwd=cwd, check=True)


def stale(output, inputs):
    return not output.exists() or any(
        p.is_file() and p.stat().st_mtime > output.stat().st_mtime for p in inputs
    )


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit("Install Python 3.11 or later first.")
    if not python.exists():
        venv.create(env, with_pip=True)
    marker = env / ".relay-requirements"
    if stale(marker, [root / "requirements.txt"]):
        if shutil.which("uv"):
            run("uv", "pip", "install", "--python", python, "-r", "requirements.txt")
        else:
            run(python, "-m", "ensurepip", "--upgrade")
            run(python, "-m", "pip", "install", "-r", "requirements.txt")
        marker.touch()
    os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
    inputs = [
        web / f
        for f in (
            "package-lock.json",
            "package.json",
            "next.config.mjs",
            "postcss.config.mjs",
            "tsconfig.json",
        )
    ]
    index_out = web / "out/index.html"
    app_sources = [p for p in (web / "app").rglob("*") if p.is_file()]
    build_inputs = [*inputs, *app_sources]
    out_stale = stale(index_out, build_inputs)
    if "--build" in sys.argv or out_stale:
        if not npm:
            if not index_out.is_file():
                sys.exit("Install Node.js 22+ with npm to build the console.")
            print(
                "Warning: apps/web/out/index.html is older than frontend sources; "
                "install Node.js 22+ with npm or run --build to refresh it.",
                flush=True,
            )
        else:
            if stale(web / "node_modules/.package-lock.json", inputs[:2]):
                run(npm, "ci", "--no-audit", "--no-fund", cwd=web)
            run(npm, "run", "build", cwd=web)
    port = os.getenv("PORT", "8000")
    print(f"Relay · http://127.0.0.1:{port}", flush=True)
    try:
        run(
            python,
            "-m",
            "uvicorn",
            "apps.api.app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            port,
        )
    except KeyboardInterrupt:
        pass

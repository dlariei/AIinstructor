"""
One-stop setup script for this repo.

Usage:
  python setup.py pc   # Windows laptop/desktop with Logitech wheel
  python setup.py pi   # Raspberry Pi car controller
"""

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path
from venv import EnvBuilder


ROOT = Path(__file__).parent.resolve()
VENV_DIR = ROOT / ".venv"


def run(cmd, **kwargs):
    print(f"--> {' '.join(cmd)}")
    subprocess.check_call(cmd, **kwargs)


def ensure_venv():
    if VENV_DIR.exists():
        return
    print(f"Creating virtual environment at {VENV_DIR}")
    EnvBuilder(with_pip=True).create(VENV_DIR)


def python_exe():
    if platform.system().lower().startswith("win"):
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def install_requirements(target):
    req_file = ROOT / f"requirements-{target}.txt"
    if not req_file.exists():
        raise SystemExit(f"Missing requirements file: {req_file}")
    # Use python -m pip install instead of pip.exe directly (fixes Windows upgrade issues)
    run([str(python_exe()), "-m", "pip", "install", "--upgrade", "pip"])
    run([str(python_exe()), "-m", "pip", "install", "-r", str(req_file)])


def maybe_install_gpio_system_pkg():
    # On Raspberry Pi, RPi.GPIO is often preinstalled; keep best-effort apt install.
    if platform.system().lower().startswith("linux"):
        try:
            run(["sudo", "apt-get", "update"])
            run(["sudo", "apt-get", "install", "-y", "python3-rpi.gpio"])
        except Exception as exc:
            print(f"Skipping apt install (not fatal): {exc}")


def main():
    parser = argparse.ArgumentParser(description="Setup this project.")
    parser.add_argument("target", choices=["pc", "pi"], help="pc or pi")
    args = parser.parse_args()

    ensure_venv()
    install_requirements(args.target)

    if args.target == "pi":
        maybe_install_gpio_system_pkg()
        print("\nPi deps installed. Run with:\n  source .venv/bin/activate\n  python car/picontrolserverv2.py\n")
    else:
        print("\nPC deps installed. Run with:\n  .\\.venv\\Scripts\\activate\n  python ground\\wheel_to_pi_steer.py\n")


if __name__ == "__main__":
    main()

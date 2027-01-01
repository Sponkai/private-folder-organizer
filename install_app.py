#!/usr/bin/env python3
"""Guided one-time setup for this demo (Windows).

Double-click INSTALL.bat instead of running this file by hand. The setup:

1. checks Python (3.12 or newer) and, for windowed demos, Tkinter;
2. installs Pillow inside a private .venv folder (Demo B only);
3. checks Ollama, opens the official download page if it is missing and
   starts it if it is installed but not running (Demos A and B);
4. downloads the local AI model once with "ollama pull" (Demos A and B);
5. starts the app.

Safety rules: no administrator rights, no registry or startup changes, no
passwords, nothing is downloaded behind your back. The only downloads are
Pillow from PyPI (into .venv), the Ollama model (through the Ollama app) and
the official installers that you choose to download and run yourself from
python.org and ollama.com.

Options (also used by the automated checks):
    --check      report what is installed and exit (changes nothing)
    --dry-run    print the plan, change nothing, open no browser
    --yes        answer yes to every question (non-interactive)
    --no-start   do not launch the app at the end
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
OLLAMA_URL = "http://127.0.0.1:11434"
PYTHON_PAGE = "https://www.python.org/downloads/windows/"
OLLAMA_PAGE = "https://ollama.com/download/windows"
MIN_PYTHON = (3, 12)
PILLOW_SPEC = "pillow>=10.1"

# HTTP calls to the local Ollama must never go through a system proxy.
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))

APPS = (
    {
        "entry": "assistente_privado.py",
        "title": "Private document assistant",
        "tk": True,
        "ollama": True,
        "model": "qwen3:8b",
        "pillow": False,
    },
    {
        "entry": "extrair_faturas.py",
        "title": "Invoice extraction to CSV",
        "tk": False,
        "ollama": True,
        "model": "gemma4:12b",
        "pillow": True,
    },
    {
        "entry": "organizador.py",
        "title": "Private folder organiser",
        "tk": True,
        "ollama": False,
        "model": None,
        "pillow": False,
    },
)


class Flags:
    def __init__(self, args):
        self.check = args.check
        self.dry_run = args.dry_run
        self.yes = args.yes
        self.no_start = args.no_start


def say(text=""):
    print(text, flush=True)


def detect_app(folder):
    for app in APPS:
        if (folder / app["entry"]).is_file():
            return app
    return None


def python_version_ok():
    return sys.version_info >= MIN_PYTHON


def tkinter_ok():
    try:
        return subprocess.call(
            [sys.executable, "-c", "import tkinter"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) == 0
    except OSError:
        return False


def venv_python():
    candidate = APP_DIR / ".venv" / "Scripts" / "python.exe"
    return candidate if candidate.is_file() else None


def pillow_ok(python_exe):
    if not python_exe:
        return False
    try:
        return subprocess.call(
            [str(python_exe), "-c", "import PIL"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) == 0
    except OSError:
        return False


def find_ollama():
    found = shutil.which("ollama")
    candidates = [Path(found)] if found else []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Programs" / "Ollama" / "ollama.exe")
    candidates.append(Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Ollama" / "ollama.exe")
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def find_ollama_app(ollama_exe):
    """The tray app that starts the local Ollama server on Windows."""
    if ollama_exe is None:
        return None
    for name in ("ollama app.exe", "ollama.exe"):
        candidate = ollama_exe.with_name(name)
        if candidate.is_file():
            return candidate
    return None


def server_up():
    try:
        with _LOCAL.open(OLLAMA_URL + "/api/version", timeout=1.5) as resp:
            return resp.status == 200
    except Exception:
        return False


def installed_models():
    """Names reported by the local Ollama, or None when it is not reachable."""
    try:
        with _LOCAL.open(OLLAMA_URL + "/api/tags", timeout=2.0) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
        return [str(item.get("name", "")) for item in payload.get("models", [])]
    except Exception:
        return None


def model_installed(model):
    names = installed_models()
    if names is None:
        return None
    return model in names


def wait_for_server(seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if server_up():
            return True
        time.sleep(1)
    return server_up()


def open_page(url, flags):
    if flags.dry_run:
        say("  [dry-run] Would open " + url)
        return
    if os.environ.get("APP_INSTALL_NO_BROWSER"):
        say("  Open this address in your browser: " + url)
        return
    try:
        if not webbrowser.open(url):
            say("  Open this address in your browser: " + url)
    except Exception:
        say("  Open this address in your browser: " + url)


def ask_yes(question, default_yes, flags):
    if flags.yes:
        return True
    if flags.dry_run:
        return False
    suffix = "[Y/n]" if default_yes else "[y/N]"
    while True:
        try:
            answer = input(question + " " + suffix + " ").strip().lower()
        except EOFError:
            # No one can confirm: never treat a closed input as a "yes".
            return False
        if answer == "":
            return default_yes
        if answer in ("y", "yes", "s", "sim"):
            return True
        if answer in ("n", "no", "nao", "não"):
            return False
        say("  Please answer y or n.")


def wait_enter(text, flags):
    if flags.yes or flags.dry_run:
        return
    try:
        input(text)
    except EOFError:
        pass


def check_report(app):
    say("App: " + app["title"] + " (" + app["entry"] + ")")
    say("Python: " + sys.version.split()[0] + " at " + sys.executable)
    say("Python 3.12 or newer: " + ("yes" if python_version_ok() else "NO"))
    if app["tk"]:
        say("Tkinter: " + ("ok" if tkinter_ok() else "MISSING"))
    if app["pillow"]:
        vpy = venv_python()
        if pillow_ok(vpy):
            say("Pillow: installed in .venv")
        elif vpy:
            say("Pillow: missing in .venv (INSTALL.bat installs it)")
        else:
            say("Pillow: no .venv yet (INSTALL.bat creates it and installs Pillow)")
    if app["ollama"]:
        exe = find_ollama()
        say("Ollama program: " + (str(exe) if exe else "not found"))
        up = server_up()
        say("Ollama server: " + ("running at " + OLLAMA_URL if up else "not running"))
        if up:
            state = model_installed(app["model"])
            say("Model " + app["model"] + ": " + ("installed" if state else "not downloaded yet"))
    return 0


def ensure_tkinter(flags):
    if tkinter_ok():
        return True
    say("Tkinter (the Python window toolkit) is missing from this Python.")
    say("Run the Python installer from python.org again, choose Modify, tick")
    say('"tcl/tk and IDLE" and finish. Then run INSTALL.bat again.')
    return False


def ensure_pillow(flags):
    """Return the .venv interpreter when Pillow is ready (or planned), else None."""
    vpy = venv_python()
    if pillow_ok(vpy):
        say("Pillow is already installed in the local .venv folder.")
        return vpy
    if flags.dry_run:
        say("  [dry-run] Would create .venv in this folder and install " + PILLOW_SPEC + " from PyPI into it.")
        return None
    if vpy is None:
        say("Creating a private Python environment in .venv (this folder only)...")
        try:
            rc = subprocess.call([sys.executable, "-m", "venv", str(APP_DIR / ".venv")])
        except OSError as exc:
            say("Could not start Python: " + str(exc))
            return None
        vpy = venv_python()
        if rc != 0 or vpy is None:
            say("Could not create the .venv folder. Check that Python was installed with")
            say('the "pip" and "venv" options, then run INSTALL.bat again.')
            return None
    say("Installing Pillow inside .venv (one-time download from PyPI)...")
    try:
        rc = subprocess.call([
            str(vpy), "-m", "pip", "install", "--disable-pip-version-check",
            "--only-binary=:all:", PILLOW_SPEC,
        ])
    except OSError as exc:
        say("Could not start pip: " + str(exc))
        return None
    if rc != 0 or not pillow_ok(vpy):
        say("Pillow could not be installed. Connect to the internet once and run")
        say("INSTALL.bat again. Only the .venv folder in this folder was touched")
        say("(it may be incomplete; delete it if you want to start clean).")
        return None
    return vpy


def ensure_ollama(flags):
    """Return the Ollama executable when the local server is answered by it."""
    exe = find_ollama()
    if exe is None:
        say("Ollama (the free app that runs the AI model on this PC) is not installed.")
        for _ in range(2):
            say("I will open the official download page: " + OLLAMA_PAGE)
            open_page(OLLAMA_PAGE, flags)
            if flags.dry_run:
                say("  [dry-run] Would wait for you to install Ollama from ollama.com.")
                return None
            wait_enter("Install Ollama, then come back to this window and press Enter...", flags)
            exe = find_ollama()
            if exe is not None:
                break
        if exe is None:
            say("Ollama was not found yet. Install it from ollama.com and run INSTALL.bat again.")
            return None
    if server_up():
        return exe
    if flags.dry_run:
        say("  [dry-run] Ollama is installed but not running; setup would start it and wait for it.")
        return exe
    app = find_ollama_app(exe)
    if app is not None:
        say("Starting Ollama...")
        try:
            subprocess.Popen(
                [str(app)], cwd=str(app.parent),
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass
        if wait_for_server(45):
            say("Ollama is running.")
            return exe
    for _ in range(3):
        say("Ollama is not answering yet. Open 'Ollama' from the Start menu, wait a few")
        say("seconds, then press Enter to check again.")
        wait_enter("Press Enter to check again...", flags)
        if server_up():
            return exe
    say("Ollama is still not responding. Start it from the Start menu and run INSTALL.bat again.")
    return None


def ensure_model(exe, model, flags):
    """True = model ready, None = skipped by the user, False = download failed."""
    if flags.dry_run:
        if exe is None:
            say("  [dry-run] Would install Ollama, start it and download the model " + model + ".")
        elif not server_up():
            say("  [dry-run] Would start Ollama and download the model " + model + " if it is missing.")
        else:
            say("  [dry-run] Would make sure the model " + model + " is downloaded (ollama pull " + model + ").")
        return True
    state = model_installed(model)
    if state:
        say("The model " + model + " is already downloaded.")
        return True
    say("The AI model " + model + " is not downloaded yet. It is a one-time download of")
    say("several GB; after that the app runs offline on this PC.")
    if not ask_yes("Download the model now?", True, flags):
        say("Skipped. You can download it later with: ollama pull " + model)
        return None
    say("Downloading " + model + " (this can take a while)...")
    try:
        rc = subprocess.call([str(exe), "pull", model])
    except OSError as exc:
        say("Could not start Ollama: " + str(exc))
        return False
    if rc != 0 or not model_installed(model):
        say("The model download did not finish. Check your internet connection and run")
        say("INSTALL.bat again.")
        return False
    say("The model " + model + " is ready.")
    return True


def launch_command(app, vpy):
    if vpy is not None:
        base = vpy
    else:
        base = Path(sys.executable)
    # Windowed apps use pythonw (no console). Console tools (Demo B) must keep
    # python.exe so the user sees progress and any error message.
    windowed = base.with_name("pythonw.exe")
    if app["tk"] and windowed.is_file():
        return str(windowed)
    return str(base)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="Guided setup for this local Windows demo.")
    parser.add_argument("--check", action="store_true", help="report what is installed and exit")
    parser.add_argument("--dry-run", action="store_true", help="print the plan and change nothing")
    parser.add_argument("--yes", action="store_true", help="answer yes to every question")
    parser.add_argument("--no-start", action="store_true", help="do not launch the app at the end")
    flags = Flags(parser.parse_args(argv))

    app = detect_app(APP_DIR)
    if app is None:
        say("This folder does not contain a known demo app. Keep install_app.py and")
        say("INSTALL.bat next to the app file and try again.")
        return 1
    if flags.check:
        return check_report(app)

    say("=" * 64)
    say(app["title"] + " - guided setup")
    say("=" * 64)
    say("This only sets up the app in this folder. No administrator rights, no")
    say("Windows settings, no passwords. You can stop at any question with Ctrl+C.")
    say("")

    if not python_version_ok():
        say("Python " + sys.version.split()[0] + " is too old. This app needs Python 3.12 or newer.")
        say("I will open the official download page: " + PYTHON_PAGE)
        say("Download it, tick \"Add python.exe to PATH\" during the installation,")
        say("then run INSTALL.bat again.")
        open_page(PYTHON_PAGE, flags)
        return 1
    say("Python " + sys.version.split()[0] + ": OK")

    if app["tk"] and not ensure_tkinter(flags):
        return 1

    vpy = None
    if app["pillow"]:
        vpy = ensure_pillow(flags)
        if vpy is None and not flags.dry_run:
            return 1

    skipped_model = False
    if app["ollama"]:
        exe = ensure_ollama(flags)
        if exe is None and not flags.dry_run:
            return 1
        state = ensure_model(exe, app["model"], flags)
        if state is False:
            return 1
        skipped_model = state is None
        if skipped_model and flags.dry_run:
            return 0

    if flags.dry_run:
        say("")
        say("Dry run finished. Nothing was downloaded, installed or started.")
        return 0

    if skipped_model:
        say("")
        say("Setup finished, but the AI model " + app["model"] + " is still missing.")
        say("The app needs it to answer. Run INSTALL.bat again when you are ready")
        say("to download it (ollama pull " + app["model"] + ").")
        wait_enter("Press Enter to close this window...", flags)
        return 0

    say("")
    say("Setup complete: " + app["title"] + " is ready.")
    if flags.no_start:
        say("Run INSTALL.bat again to start the app.")
        return 0
    if ask_yes("Start the app now?", True, flags):
        command = [launch_command(app, vpy), str(APP_DIR / app["entry"])]
        try:
            subprocess.Popen(command, cwd=str(APP_DIR))
        except OSError as exc:
            say("Could not start the app: " + str(exc))
            say("Double-click INSTALL.bat again to retry.")
            return 1
        say("Starting " + app["title"] + "... you can close this window.")
    else:
        say("To start it later, double-click INSTALL.bat again.")
        wait_enter("Press Enter to close this window...", flags)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        say("")
        say("Cancelled. Only what was already finished stays (for example .venv).")
        raise SystemExit(130)

"""Interactive privacy-preserving login helper for Calend'INT (CAMPUS CAS).

The password is typed directly into a local window (or terminal prompt), sent
straight to CAMPUS CAS, and never written to disk or returned to the AI client:
only the resulting Calend'INT JWT token is saved to the local session file.

    calendint-mcp login            # local login window
    calendint-mcp login --console  # terminal prompt
    calendint-mcp status           # check if the local session is still valid
    calendint-mcp logout           # remove the local session file
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import sys
import threading
from pathlib import Path

import httpx

from calendint_mcp.client import (
    DEFAULT_BASE_URL,
    CalendintAPIError,
    CalendintClient,
    resolve_session_file,
)

EXIT_OK, EXIT_CANCELLED, EXIT_FAILED = 0, 1, 2


async def _async_login(username: str, password: str, session_file: Path, base_url: str) -> dict:
    client = CalendintClient(base_url=base_url, session_file=session_file)
    try:
        return await client.login(username, password, save_session=True)
    finally:
        await client.aclose()


async def _async_status(session_file: Path, base_url: str) -> tuple[bool, dict | None]:
    if not session_file.is_file():
        return False, None
    client = CalendintClient(base_url=base_url, session_file=session_file)
    try:
        status = await client.reload_session_file()
        return True, status
    except (CalendintAPIError, httpx.HTTPError, ValueError, OSError):
        return False, None
    finally:
        await client.aclose()


def do_login(username: str, password: str, session_file: Path, base_url: str) -> dict:
    """Run CAMPUS CAS authentication and save the JWT to `session_file`."""
    if not username or not password:
        raise ValueError("Identifiant et mot de passe requis.")
    return asyncio.run(_async_login(username, password, session_file, base_url))


def console_login(session_file: Path, base_url: str) -> int:
    try:
        username = input("Identifiant CAMPUS (CAS) : ").strip()
        password = getpass.getpass("Mot de passe (non affiché) : ")
    except (EOFError, KeyboardInterrupt):
        print("\nAnnulé.")
        return EXIT_CANCELLED
    try:
        status = do_login(username, password, session_file, base_url)
    except (CalendintAPIError, httpx.HTTPError, ValueError, OSError) as exc:
        print(f"Échec de la connexion : {exc}", file=sys.stderr)
        return EXIT_FAILED
    finally:
        password = ""
    user = status.get("user") or {}
    label = user.get("full_name") or user.get("email") or "utilisateur"
    print(f"Connecté en tant que {label}. Session enregistrée dans {session_file}")
    return EXIT_OK


def gui_login(session_file: Path, base_url: str, timeout: float) -> int:
    import tkinter as tk
    from tkinter import ttk

    result = {"code": EXIT_CANCELLED}
    root = tk.Tk()
    root.title("Calend'INT — connexion CAMPUS")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    frame = ttk.Frame(root, padding=16)
    frame.grid()
    ttk.Label(
        frame,
        text=(
            "Un assistant IA demande l'accès à Calend'INT.\n"
            "Votre mot de passe va directement au CAS ; l'IA ne le voit jamais."
        ),
        justify="left",
    ).grid(column=0, row=0, columnspan=2, sticky="w", pady=(0, 12))

    user_var = tk.StringVar()
    pass_var = tk.StringVar()
    ttk.Label(frame, text="Identifiant CAMPUS").grid(column=0, row=1, sticky="w")
    user_entry = ttk.Entry(frame, textvariable=user_var, width=32)
    user_entry.grid(column=1, row=1, pady=2)
    ttk.Label(frame, text="Mot de passe").grid(column=0, row=2, sticky="w")
    pass_entry = ttk.Entry(frame, textvariable=pass_var, show="•", width=32)
    pass_entry.grid(column=1, row=2, pady=2)

    status_lbl = ttk.Label(frame, text=f"Serveur : {base_url}", foreground="gray")
    status_lbl.grid(column=0, row=3, columnspan=2, sticky="w", pady=(8, 8))

    buttons = ttk.Frame(frame)
    buttons.grid(column=0, row=4, columnspan=2, sticky="e")
    cancel_btn = ttk.Button(buttons, text="Annuler", command=root.destroy)
    cancel_btn.grid(column=0, row=0, padx=4)
    ok_btn = ttk.Button(buttons, text="Se connecter")
    ok_btn.grid(column=1, row=0)

    outcome: dict[str, object] = {}

    def worker(username: str, password: str) -> None:
        try:
            do_login(username, password, session_file, base_url)
            outcome["ok"] = True
        except (CalendintAPIError, httpx.HTTPError, ValueError, OSError) as exc:
            outcome["error"] = str(exc) or exc.__class__.__name__

    def poll(thread: threading.Thread) -> None:
        if thread.is_alive():
            root.after(150, poll, thread)
            return
        if outcome.get("ok"):
            result["code"] = EXIT_OK
            root.destroy()
            return
        status_lbl.configure(text=f"Échec : {outcome.get('error')}", foreground="red")
        pass_var.set("")
        for widget in (ok_btn, cancel_btn, user_entry, pass_entry):
            widget.state(["!disabled"])
        pass_entry.focus_set()

    def submit(*_: object) -> None:
        username = user_var.get().strip()
        password = pass_var.get()
        if not username or not password:
            status_lbl.configure(text="Identifiant et mot de passe requis.", foreground="red")
            return
        outcome.clear()
        for widget in (ok_btn, cancel_btn, user_entry, pass_entry):
            widget.state(["disabled"])
        status_lbl.configure(text="Connexion en cours…", foreground="gray")
        thread = threading.Thread(target=worker, args=(username, password), daemon=True)
        thread.start()
        root.after(150, poll, thread)

    ok_btn.configure(command=submit)
    root.bind("<Return>", submit)
    root.bind("<Escape>", lambda *_: root.destroy())
    user_entry.focus_force()
    root.after(int(timeout * 1000), root.destroy)
    root.lift()
    root.mainloop()
    return result["code"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="calendint-mcp",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("command", choices=["login", "logout", "status"])
    parser.add_argument(
        "--console",
        action="store_true",
        help="Prompt in the terminal instead of opening a login window.",
    )
    parser.add_argument(
        "--session",
        type=Path,
        default=resolve_session_file(),
        help="Path to the local JWT session file (default: .calendint_session.json).",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("CALENDINT_BASE_URL", DEFAULT_BASE_URL),
        help=f"Calend'INT base URL (default: {DEFAULT_BASE_URL}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        help="Seconds before the login window closes automatically (default: 300).",
    )
    args = parser.parse_args(argv)

    if args.command == "logout":
        if args.session.exists():
            args.session.unlink()
            print(f"Session supprimée ({args.session}).")
        else:
            print("Aucune session enregistrée.")
        return EXIT_OK

    if args.command == "status":
        ok, status = asyncio.run(_async_status(args.session, args.base_url))
        if ok and status:
            user = status.get("user") or {}
            label = user.get("full_name") or user.get("email") or "utilisateur"
            print(f"Session valide ({label}). Mode authentifié.")
            return EXIT_OK
        print(
            "Aucune session enregistrée valide (mode public actif). "
            "Lancez `calendint-mcp login` pour vous connecter."
        )
        return EXIT_FAILED

    if args.console:
        return console_login(args.session, args.base_url)
    return gui_login(args.session, args.base_url, args.timeout)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Demo C — a private folder organiser with a Tkinter HUD.

It sorts and renames files by type and date without deleting or overwriting
anything. By default it runs in dry-run mode and only accepts folders inside
``demos/C/teste/``. That fence is deliberate: the demo should never be able
to touch a real folder by accident.

Usage:
    python organizador.py
    python organizador.py --pasta demos/C/teste --simular
    python organizador.py --pasta demos/C/teste --aplicar
    python organizador.py --pasta demos/C/teste --simular --json
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import json
import math
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]  # repo root, so the window can show paths like demos\C\teste
DEFAULT_FOLDER = BASE / "teste"
LOG_NAME = "organizador.log"


def display_path(folder: Path) -> str:
    """Show a short relative path in the window instead of a full personal path."""
    try:
        return str(folder.resolve().relative_to(ROOT)).replace("/", "\\")
    except ValueError:
        return str(folder)

# HUD colours, same as the other demos
BG = "#03070f"
HEADER_BG = "#050d1b"
CARD = "#081a30"
CHAT_HEAD = "#071427"
INPUT_BG = "#050e1c"
BORDER = "#16375c"
TEXT = "#eaf6ff"
MUTED = "#86a6cc"
DIM = "#5b7899"
ACCENT = "#00e5ff"
ACCENT_BRIGHT = "#b9f6ff"
ACCENT2 = "#9b7bff"
OK = "#2fffb0"
WARN = "#ffc857"
ERR = "#ff5470"

# Folder name -> file extensions. A keyword in the file name wins over the extension.
TYPES = {
    "faturas": {".pdf"},
    "contratos": {".docx", ".doc"},
    "outros": {".txt", ".md", ".csv", ".xlsx", ".png", ".jpg", ".jpeg"},
}
KEYWORDS = {
    "faturas": ("fatura", "recibo", "invoice", "ft_"),
    "contratos": ("contrato", "acordo", "contract"),
}


# One planned move: original name, destination (relative to the folder), type and date.
@dataclass
class Move:
    origem: str
    destino: str
    tipo: str
    data: str
    aplicado: bool = False


class ApplyError(RuntimeError):
    """A move failed part-way; ``applied`` holds the moves that already happened."""

    def __init__(self, message: str, applied: list[Move]) -> None:
        super().__init__(message)
        self.applied = applied


def _slug(name: str) -> str:
    """Turn a file name into a safe slug: no accents, only letters, digits, dot, dash and underscore."""
    s = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("._")
    return s[:70] or "ficheiro"


def classify(path: Path) -> str:
    """Decide which folder a file belongs to (name keywords first, then extension)."""
    ext = path.suffix.lower()
    low = path.stem.lower()
    for kind, words in KEYWORDS.items():
        if any(w in low for w in words):
            return kind
    for kind, exts in TYPES.items():
        if ext in exts:
            return kind
    return "outros"


def file_date(path: Path) -> str:
    """File date (YYYY-MM-DD) taken from the modified time. Never made up."""
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")
    except OSError:
        return dt.datetime.now().strftime("%Y-%m-%d")


def plan_moves(folder: Path) -> list[Move]:
    """Work out where each file would go, without touching anything."""
    folder = folder.resolve()
    moves: list[Move] = []
    used: set[str] = set()  # names already claimed in this run (Windows ignores case)
    for path in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        # Skip subfolders, the log file itself and Windows shortcuts.
        if not path.is_file() or path.name == LOG_NAME:
            continue
        if path.suffix.lower() == ".lnk":
            continue
        kind = classify(path)
        date = file_date(path)
        stem = _slug(path.stem)
        ext = path.suffix.lower()
        # Pattern: YYYY-MM-DD_type_original-name.ext
        base_name = f"{date}_{kind}_{stem}{ext}"
        dest = folder / kind / base_name
        # If that name is taken, try _2, _3 ... so nothing is ever overwritten.
        n = 2
        while str(dest).lower() in used or dest.exists():
            dest = folder / kind / f"{date}_{kind}_{stem}_{n}{ext}"
            n += 1
        used.add(str(dest).lower())
        moves.append(Move(origem=path.name, destino=f"{kind}/{dest.name}", tipo=kind, data=date))
    return moves


def apply_moves(folder: Path, moves: list[Move], *, dry_run: bool) -> list[Move]:
    """Perform the moves (or just pretend to when dry_run is True). Never deletes or overwrites.

    If a move fails part-way, ApplyError is raised with the moves that were already
    applied, so the caller can still write them to the log.
    """
    folder = folder.resolve()
    result: list[Move] = []
    for move in moves:
        src = folder / move.origem
        dst = folder / move.destino
        item = Move(move.origem, move.destino, move.tipo, move.data, aplicado=False)
        if not dry_run:
            if not src.is_file():
                continue
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists():
                    raise FileExistsError(f"Destino já existe: {dst}")
                src.rename(dst)
            except OSError as exc:
                raise ApplyError(f"{exc} ({move.origem} -> {move.destino})", result) from exc
            item.aplicado = True
        result.append(item)
    return result


def write_log(folder: Path, moves: list[Move]) -> Path:
    """Append moves that really happened to organizador.log in the working folder.

    Simulations never call this: a dry run leaves the folder exactly as it was.
    """
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [f"[{stamp}] APLICADO · {len(moves)} ficheiro(s)"]
    for m in moves:
        lines.append(f"  {m.origem}  ->  {m.destino}")
    path = folder / LOG_NAME
    with path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


# ---------------------------------------------------------------------------
# The Tkinter window: folder picker, dry-run switch, action buttons and a log
# panel that shows the plan before anything happens.
# ---------------------------------------------------------------------------
def _enable_dpi_awareness() -> None:
    # Without this the window looks blurry on Windows laptops with scaling above 100%.
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def _hover(btn, bg1, bg2, fg1, fg2, bd1, bd2) -> None:
    """Swap a button's colours on mouse enter/leave."""
    btn.bind("<Enter>", lambda _e: btn.configure(bg=bg2, fg=fg2, highlightbackground=bd2))
    btn.bind("<Leave>", lambda _e: btn.configure(bg=bg1, fg=fg1, highlightbackground=bd1))


class OrganizadorApp:
    """Main window. All folder work goes through plan_moves() and apply_moves()."""

    W, H = 820, 640

    def __init__(
        self, root, *, folder: Path = DEFAULT_FOLDER, marker: str | None = None,
        autoclose: float = 0.0, auto_demo: bool = False, initial_dry: bool = True,
    ):
        import tkinter as tk
        from tkinter import font as tkfont
        from tkinter import messagebox

        self.tk = tk
        self.messagebox = messagebox
        self.root = root
        self.folder = folder.resolve()
        self.marker = Path(marker) if marker else None
        self.autoclose = autoclose
        self._closing = False
        self._pulse = 0.0
        self._last_result: list[Move] = []

        # Fonts that ship with Windows; fall back to Tk's default if one is missing.
        families = set(tkfont.families(root))
        self.f_mono = next((f for f in ("Cascadia Mono", "Consolas", "Courier New") if f in families), "TkFixedFont")
        self.f_display = "Bahnschrift" if "Bahnschrift" in families else ("Segoe UI" if "Segoe UI" in families else "TkDefaultFont")
        self.f_ui = "Segoe UI" if "Segoe UI" in families else "TkDefaultFont"

        root.title("Organizador de Pastas · Demo C")
        root.configure(bg=BG)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = max(20, (sw - self.W) // 2)
        y = max(20, (sh - self.H - 40) // 2)
        root.geometry(f"{self.W}x{self.H}+{x}+{y}")
        root.minsize(720, 560)
        root.attributes("-topmost", True)
        root.protocol("WM_DELETE_WINDOW", self._close)
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(3, weight=1)

        self._build_ui()
        self._animate()
        if initial_dry:
            self._refresh_plan()
        else:
            # CLI --aplicar: start with simulation off; the window still asks before moving.
            self.dry_var.set(False)
            self._on_dry_change()
        if auto_demo:
            root.after(700, self._auto_demo)

    def _auto_demo(self) -> None:
        """Run the real thing automatically for portfolio screenshots (demo folder only)."""
        self.dry_var.set(False)
        self._on_dry_change()
        self._run(skip_confirm=True)

    def _build_ui(self) -> None:
        tk = self.tk
        root = self.root

        # Top strip with the demo name and the safety promise.
        strip = tk.Frame(root, bg=HEADER_BG)
        strip.grid(row=0, column=0, sticky="ew")
        tk.Label(strip, text="◢  ORGANIZADOR PRIVADO  ·  DEMO C", bg=HEADER_BG, fg=ACCENT,
                 font=(self.f_mono, 8, "bold"), padx=18, pady=7).pack(side="left")
        tk.Label(strip, text="● sem eliminações · 100% local", bg=HEADER_BG, fg=OK,
                 font=(self.f_mono, 8), padx=18).pack(side="right")
        tk.Frame(root, bg=ACCENT, height=2).grid(row=1, column=0, sticky="ew")

        # Title block with the animated reactor.
        head = tk.Frame(root, bg=BG)
        head.grid(row=2, column=0, sticky="ew", padx=18, pady=(14, 6))
        self.reactor = tk.Canvas(head, width=64, height=64, bg=BG, highlightthickness=0, bd=0)
        self.reactor.pack(side="left", padx=(0, 14))
        self._draw_reactor()
        titles = tk.Frame(head, bg=BG)
        titles.pack(side="left", fill="x", expand=True)
        tk.Label(titles, text="Organizador de Pastas", bg=BG, fg=ACCENT,
                 font=(self.f_display, 20, "bold")).pack(anchor="w")
        tk.Label(titles, text="Ordena por tipo e data · modo simulação ligado por defeito",
                 bg=BG, fg=MUTED, font=(self.f_ui, 9)).pack(anchor="w", pady=(1, 0))

        # Main area: where to work, what to do, and the operation log below.
        body = tk.Frame(root, bg=BG)
        body.grid(row=3, column=0, sticky="nsew", padx=18, pady=(4, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(4, weight=1)

        tk.Label(body, text="PASTA DE TRABALHO", bg=BG, fg=ACCENT2, font=(self.f_mono, 8, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 4))
        prow = tk.Frame(body, bg=BG)
        prow.grid(row=1, column=0, sticky="ew")
        prow.grid_columnconfigure(0, weight=1)
        self.path_box = tk.Frame(prow, bg=INPUT_BG, highlightthickness=1, highlightbackground=BORDER)
        self.path_box.grid(row=0, column=0, sticky="ew")
        self.path_var = tk.StringVar(value=display_path(self.folder))
        self.path_entry = tk.Entry(self.path_box, textvariable=self.path_var, bg=INPUT_BG, fg=TEXT,
                                   insertbackground=ACCENT, relief="flat", font=(self.f_mono, 10), bd=0)
        self.path_entry.pack(fill="x", padx=12, pady=9)
        # Stop the user typing in the log without state="readonly" (which forces a white background on Windows).
        self.path_entry.bind("<Key>", lambda _e: "break")
        self.path_entry.bind("<Button-1>", lambda _e: "break")
        btn_choose = tk.Button(prow, text="ESCOLHER  ▸", command=self._choose_folder, bg=CARD, fg="#cfe6ff",
                               activebackground="#12365c", activeforeground="#ffffff", relief="flat", bd=0,
                               highlightthickness=1, highlightbackground=BORDER, cursor="hand2",
                               font=(self.f_mono, 8, "bold"), padx=13, pady=10, takefocus=0)
        btn_choose.grid(row=0, column=1, padx=(8, 0), sticky="ns")
        _hover(btn_choose, CARD, "#12365c", "#cfe6ff", "#ffffff", BORDER, ACCENT)

        # Controls row: dry-run checkbox on the left, action buttons on the right.
        ctrl = tk.Frame(body, bg=BG)
        ctrl.grid(row=2, column=0, sticky="ew", pady=(10, 9))
        self.dry_var = tk.BooleanVar(value=True)
        self.dry_chk = tk.Checkbutton(
            ctrl, text="Modo simulação (não move ficheiros)", variable=self.dry_var,
            command=self._on_dry_change, bg=BG, fg=ACCENT_BRIGHT, activebackground=BG,
            activeforeground=ACCENT, selectcolor=INPUT_BG, relief="flat", bd=0,
            highlightthickness=0, font=(self.f_ui, 9), cursor="hand2", takefocus=0,
        )
        self.dry_chk.pack(side="left")
        tk.Button(ctrl, text="REVER PLANO", command=self._refresh_plan, bg=CARD, fg="#cfe6ff",
                  activebackground="#12365c", activeforeground="#ffffff", relief="flat", bd=0,
                  highlightthickness=1, highlightbackground=BORDER, cursor="hand2",
                  font=(self.f_mono, 8, "bold"), padx=12, pady=7, takefocus=0).pack(side="right")

        self.run_btn = tk.Button(
            ctrl, text="SIMULAR  ▸", command=self._run, bg=ACCENT, fg="#02131f",
            activebackground=ACCENT_BRIGHT, activeforeground="#02131f", relief="flat", bd=0,
            highlightthickness=0, cursor="hand2", font=(self.f_mono, 8, "bold"), padx=16, pady=7, takefocus=0,
        )
        self.run_btn.pack(side="right", padx=(0, 8))

        # Log card with a small status line on top.
        card = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        card.grid(row=4, column=0, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)
        bar = tk.Frame(card, bg=CHAT_HEAD)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(bar, text="◆  REGISTO DE OPERAÇÕES", bg=CHAT_HEAD, fg=ACCENT,
                 font=(self.f_mono, 8, "bold"), padx=12, pady=6).pack(side="left")
        self.status_label = tk.Label(bar, text="simulação ligada", bg=CHAT_HEAD, fg=OK,
                                     font=(self.f_mono, 8), padx=12)
        self.status_label.pack(side="right")

        self.log = tk.Text(card, bg="#040a15", fg=TEXT, relief="flat", bd=0, wrap="word", padx=14, pady=10,
                           font=(self.f_ui, 9), highlightthickness=0, cursor="arrow", state="disabled",
                           spacing1=0, spacing2=1, spacing3=1)
        self.log.grid(row=1, column=0, sticky="nsew")
        scroll = tk.Scrollbar(card, command=self.log.yview, bg=CARD, troughcolor="#040a15",
                              activebackground="#0f8fb0", relief="flat", bd=0, width=9, highlightthickness=0)
        scroll.grid(row=1, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scroll.set)
        for tag, color, font in [
            ("head", ACCENT, (self.f_mono, 9, "bold")),
            ("ok", OK, (self.f_mono, 9)),
            ("warn", WARN, (self.f_mono, 9)),
            ("err", ERR, (self.f_ui, 10)),
            ("dim", MUTED, (self.f_ui, 10)),
            ("path", ACCENT_BRIGHT, (self.f_mono, 9)),
        ]:
            self.log.tag_configure(tag, foreground=color, font=font)

        # Footer: the two promises this tool makes.
        foot = tk.Frame(root, bg=HEADER_BG)
        foot.grid(row=4, column=0, sticky="ew")
        tk.Label(foot, text="Nunca apaga nem sobrescreve ficheiros · confinado a demos/C/teste",
                 bg=HEADER_BG, fg=DIM, font=(self.f_mono, 7), padx=18, pady=7).pack(side="left")
        tk.Label(foot, text="demos/C", bg=HEADER_BG, fg=DIM, font=(self.f_mono, 7), padx=18).pack(side="right")

    def _draw_reactor(self) -> None:
        """Draw the static parts of the HUD reactor once."""
        c = self.reactor
        c.create_oval(1, 1, 63, 63, outline="#08243a", width=1)
        c.create_oval(4, 4, 60, 60, outline="#0c3a56", width=1)
        self._r_ticks = c.create_arc(3, 3, 61, 61, start=0, extent=359, style="arc", outline="#1e7ea3", width=2, dash=(2, 6))
        self._r_outer = c.create_arc(8, 8, 56, 56, start=0, extent=74, style="arc", outline=ACCENT, width=3)
        self._r_mid = c.create_arc(16, 16, 48, 48, start=0, extent=120, style="arc", outline=ACCENT2, width=2, dash=(4, 4))
        self._r_inner = c.create_arc(22, 22, 42, 42, start=0, extent=110, style="arc", outline=ACCENT_BRIGHT, width=2)
        self._r_glow = c.create_oval(25, 25, 39, 39, outline="#116a86", width=1)
        self._r_core = c.create_oval(28, 28, 36, 36, fill="#d9fbff", outline="#7fe7ff", width=1)

    def _animate(self) -> None:
        """Slowly rotate the reactor rings and pulse the core."""
        if self._closing:
            return
        try:
            self._pulse = (self._pulse + 0.9) % 360.0
            p = self._pulse
            c = self.reactor
            c.itemconfigure(self._r_outer, start=p)
            c.itemconfigure(self._r_mid, start=(-p * 0.8) % 360.0)
            c.itemconfigure(self._r_inner, start=(-p * 1.5) % 360.0)
            c.itemconfigure(self._r_ticks, start=(p * 0.25) % 360.0)
            beat = math.sin(math.radians(p * 2.0))
            radius = 5.6 + 1.0 * beat
            c.coords(self._r_core, 32 - radius, 32 - radius, 32 + radius, 32 + radius)
            glow = radius + 5.0 + 1.0 * beat
            c.coords(self._r_glow, 32 - glow, 32 - glow, 32 + glow, 32 + glow)
        except Exception:
            return
        self.root.after(95, self._animate)

    # -- button handlers and file operations --------------------------------
    def _set_log(self, parts: list[tuple[str, str]]) -> None:
        # Replace the log text with a list of (tag, text) parts.
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        for tag, text in parts:
            self.log.insert("end", text, (tag,))
        self.log.configure(state="disabled")
        self.log.yview_moveto(0.0)

    def _choose_folder(self) -> None:
        """Ask for a folder, but only accept one inside the demo test folder."""
        from tkinter import filedialog

        chosen = filedialog.askdirectory(initialdir=str(DEFAULT_FOLDER), title="Escolher pasta (apenas dentro de demos/C/teste)")
        if not chosen:
            return
        candidate = Path(chosen).resolve()
        allowed = DEFAULT_FOLDER.resolve()
        if candidate != allowed and allowed not in candidate.parents:
            self.messagebox.showwarning("Pasta fora da zona segura",
                                        "Por segurança, esta demo só atua dentro de:\n" + str(allowed))
            return
        self.folder = candidate
        self.path_var.set(display_path(candidate))
        self._refresh_plan()

    def _on_dry_change(self) -> None:
        """Switch between simulation and real mode (labels and button colour change)."""
        dry = self.dry_var.get()
        self.run_btn.configure(text="SIMULAR  ▸" if dry else "ORGANIZAR  ▸",
                               bg=ACCENT if dry else WARN)
        self.status_label.configure(text="simulação ligada" if dry else "modo real (sem apagar nada)",
                                    fg=OK if dry else WARN)
        self._refresh_plan()

    def _refresh_plan(self) -> None:
        """Recompute the plan and show it in the log panel."""
        if not self.folder.is_dir():
            self._set_log([("err", f"Pasta não encontrada: {self.folder}\n")])
            return
        moves = plan_moves(self.folder)
        dry = self.dry_var.get()
        parts: list[tuple[str, str]] = [
            ("head", f"▸ PLANO — {len(moves)} ficheiro(s) · {'SIMULAÇÃO' if dry else 'MODO REAL'}\n"),
            ("dim", "Regra: AAAA-MM-DD_tipo_nome · faturas/ · contratos/ · outros/\n"),
            ("dim", "Nada é apagado; nomes repetidos ganham sufixo _2, _3…\n\n"),
        ]
        for m in moves:
            parts.append(("path", f"  {m.origem}\n"))
            parts.append(("ok" if dry else "warn", f"    → {m.destino}\n"))
        if not moves:
            parts.append(("dim", "Sem ficheiros para organizar nesta pasta.\n"))
        self._set_log(parts)
        self.status_label.configure(text=f"{len(moves)} ficheiro(s) · {'simulação' if dry else 'pronto para organizar'}",
                                    fg=OK if dry else WARN)

    def _run(self, *, skip_confirm: bool = False) -> None:
        """Run the plan: simulate by default, or move files after confirmation."""
        dry = self.dry_var.get()
        moves = plan_moves(self.folder)
        # In real mode, always ask before moving anything.
        if not dry and moves and not skip_confirm and not self.messagebox.askyesno(
            "Confirmar organização",
            f"Mover {len(moves)} ficheiro(s) dentro de {self.folder}?\nNenhum ficheiro será apagado ou sobrescrito.",
        ):
            return
        try:
            # apply_moves only renames inside this folder.
            result = apply_moves(self.folder, moves, dry_run=dry)
        except ApplyError as exc:
            result = exc.applied
            self._last_result = result
            detail: list[tuple[str, str]] = [("err", f"Erro: {exc}\n")]
            if result:
                # A later move failed, but these ones did happen: log them anyway.
                try:
                    log_path = write_log(self.folder, result)
                    detail.append(("dim", f"{len(result)} ficheiro(s) já movido(s); registo guardado em {log_path.name}\n"))
                except OSError as log_exc:
                    detail.append(("dim", f"{len(result)} ficheiro(s) já movido(s); o registo falhou: {log_exc}\n"))
            try:
                for leftover in plan_moves(self.folder):
                    detail.append(("dim", f"  ainda por organizar: {leftover.origem} → {leftover.destino}\n"))
            except OSError:
                pass
            self.status_label.configure(text="erro", fg=ERR)
            self._set_log(detail)
            return
        except Exception as exc:
            self.status_label.configure(text="erro", fg=ERR)
            self._set_log([("err", f"Erro: {exc}\n")])
            return
        self._last_result = result
        log_name = ""
        if not dry and result:
            try:
                # Only real moves are logged; a simulation leaves the folder untouched.
                log_name = write_log(self.folder, result).name
            except OSError as exc:
                self.status_label.configure(text="erro", fg=ERR)
                self._set_log([("err", f"Os ficheiros foram movidos, mas o registo falhou: {exc}\n")])
                return
        if not dry and not result:
            # Nothing loose to organise: no log was written, so do not mention one.
            head_line = "◆ NADA PARA ORGANIZAR — 0 ficheiro(s)\n"
            dim_line = "Não há ficheiros soltos nesta pasta; nada foi alterado nem registado.\n\n"
        else:
            head_line = f"◆ {'SIMULAÇÃO CONCLUÍDA' if dry else 'ORGANIZAÇÃO CONCLUÍDA'} — {len(result)} ficheiro(s)\n"
            dim_line = "Nada foi alterado no disco.\n\n" if dry else f"Registo guardado em {log_name}\n\n"
        parts: list[tuple[str, str]] = [("head", head_line), ("dim", dim_line)]
        for m in result:
            parts.append(("path", f"  {m.origem}\n"))
            parts.append(("ok" if dry else "warn", f"    → {m.destino} {'[simulado]' if dry else '[movido]'}\n"))
        self._set_log(parts)
        self.status_label.configure(text=f"{'simulado' if dry else 'concluído'} · {len(result)} ficheiro(s)", fg=OK)
        self._write_marker(dry, result)
        if self.autoclose > 0:
            self.root.after(int(self.autoclose * 1000), self._close)

    def _write_marker(self, dry: bool, moves: list[Move]) -> None:
        """Save the result and window position as JSON (for screenshot scripts)."""
        if not self.marker:
            return
        try:
            self.root.update_idletasks()
            payload = {
                "rect": [self.root.winfo_rootx(), self.root.winfo_rooty(), self.root.winfo_width(), self.root.winfo_height()],
                "dry_run": dry,
                "folder": str(self.folder),
                "moves": [{"origem": m.origem, "destino": m.destino, "aplicado": m.aplicado} for m in moves],
            }
            self.marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _close(self) -> None:
        self._closing = True
        # Stop the animation loop before destroying the window.
        try:
            self.root.destroy()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Demo C — private folder organiser (Tkinter HUD)")
    parser.add_argument("--pasta", default=str(DEFAULT_FOLDER))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--simular", action="store_true", help="only simulate, never write anything (default)")
    mode.add_argument("--aplicar", action="store_true", help="move files for real (restricted to demos/C/teste)")
    parser.add_argument("--json", action="store_true", help="print the plan/result as JSON and exit (no window)")
    parser.add_argument("--marker", help="JSON file for screenshot scripts")
    parser.add_argument("--autoclose", type=float, default=0.0)
    parser.add_argument("--auto-demo", action="store_true", help="run automatically on the test folder (portfolio screenshots)")
    args = parser.parse_args(argv)

    # Hard safety check: refuse any folder outside the demo test folder.
    folder = Path(args.pasta).resolve()
    allowed = DEFAULT_FOLDER.resolve()
    if folder != allowed and allowed not in folder.parents:
        raise SystemExit(f"Pasta fora da zona segura ({allowed}): {folder}")

    # JSON mode: no window, just the plan (or the result when --aplicar is passed).
    if args.json:
        dry = not args.aplicar
        moves = plan_moves(folder)
        if dry:
            # A simulation never writes anything, not even the log.
            print(json.dumps({
                "pasta": str(folder), "dry_run": True, "total": len(moves),
                "movimentos": [{"origem": m.origem, "destino": m.destino} for m in moves],
            }, ensure_ascii=False, indent=2))
            return 0
        try:
            result = apply_moves(folder, moves, dry_run=False)
        except ApplyError as exc:
            result = exc.applied
            error = str(exc)
            if result:
                try:
                    write_log(folder, result)
                except OSError as log_exc:
                    # Still answer with JSON: the moves happened, only the log failed.
                    error = f"{error} (registo falhou: {log_exc})"
            print(json.dumps({
                "pasta": str(folder), "dry_run": False, "total": len(result), "erro": error,
                "movimentos": [{"origem": m.origem, "destino": m.destino} for m in result],
            }, ensure_ascii=False, indent=2))
            return 1
        error = ""
        if result:
            try:
                write_log(folder, result)
            except OSError as log_exc:
                # The files were moved, but the log could not be written: still answer with JSON.
                error = f"registo falhou: {log_exc}"
        payload = {
            "pasta": str(folder), "dry_run": False, "total": len(result),
            "movimentos": [{"origem": m.origem, "destino": m.destino} for m in result],
        }
        if error:
            payload["erro"] = error
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if error else 0

    # Normal mode: open the Tkinter window. --aplicar starts with simulation off,
    # but the window still asks for confirmation before moving anything.
    _enable_dpi_awareness()
    import tkinter as tk

    root = tk.Tk()
    OrganizadorApp(root, folder=folder, marker=args.marker, autoclose=args.autoclose,
                   auto_demo=args.auto_demo, initial_dry=not args.aplicar)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

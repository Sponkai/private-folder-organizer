# Private folder organiser (Demo C)

A small Windows app that sorts loose files into `faturas/`, `contratos/` and `outros/` and
renames each one `YYYY-MM-DD_<type>_<name>.<ext>` using its modification date. It runs
entirely on your PC, uses no AI and no network, and never deletes or overwrites anything.
It only acts inside its own `teste/` folder, in simulation mode by default.

## What you received

| File | What it is |
|---|---|
| `INSTALL.bat` | Double-click this for the guided Windows setup: checks Python and starts the app |
| `install_app.py` | Helper used by `INSTALL.bat` (`--check` reports what is installed without changing anything) |
| `organizador.py` | The app: a Tkinter window, plus text mode with `--json` |
| `teste/` | The only folder the app is allowed to touch; shipped in its state *after* a demo run |
| `teste/faturas/`, `teste/contratos/`, `teste/outros/` | Six synthetic placeholder files already sorted into type folders |
| `capturas/` | `demo_c_organizador.png`, a screenshot of the window after the demo run |
| `README.md` | This tutorial |

The six shipped files are one-line text placeholders that only use the `.pdf`, `.docx`,
`.md` and `.txt` extensions to show classification; the app never opens a file's contents.

## Easy setup (Windows)

1. Double-click `INSTALL.bat` in this folder.
2. Follow the messages in the black window. If Python is missing, it opens the official
   download page (python.org) and waits for you.
3. The app starts in simulation mode. This demo has no AI model and needs no Ollama.

The setup needs no administrator rights, changes no Windows settings, asks for no passwords
and downloads nothing (the app only uses the Python standard library). To open the app again
later, double-click `INSTALL.bat` again. The manual steps below do the same thing by hand.

## Before you start

- Windows 10 or 11.
- Python 3.12 or newer from [python.org](https://www.python.org/downloads/) with Tkinter
  (included in the installer). No `pip install` is needed; there is no AI model and no
  Ollama requirement.
- The window needs a desktop session. `--json` mode works without a window.

**Docker alternative** — only if you have the full repository. From the repository root,
with Docker Desktop running:

```powershell
docker compose --profile tools build
docker compose run --rm tools c --json
docker compose run --rm tools c --aplicar --json
docker compose run --rm gui c     # window, Windows 11 + WSLg only
```

The container only mounts `demos/C/teste`, so the same folder fence applies. The `tools`
and `gui` services depend on the bundled `ollama` container and start it, even though
Demo C never contacts it.

## Quick start

The easiest way on Windows is `INSTALL.bat` (see above). By hand, from this folder, first
put a few loose files at the top level of `teste\` (see step 1; the shipped folder is already
sorted, so `total` is 0 as delivered):

```powershell
python organizador.py                    # window, simulation mode on
python organizador.py --json             # print the plan, change nothing
python organizador.py --aplicar --json   # move the files inside teste\ and write the log
```

## Step-by-step tutorial

1. **Create loose demo files** at the top level of `teste\` (the shipped subfolders are
   ignored by the planner). These are text placeholders with those extensions:

   ```powershell
   "demo" | Set-Content teste\fatura_atlantico_papelaria.pdf
   "demo" | Set-Content teste\recibo_cafe_central.pdf
   "demo" | Set-Content teste\contrato_prestacao_servicos.docx
   "demo" | Set-Content teste\proposta_comercial.docx
   "demo" | Set-Content teste\notas_reuniao.md
   "demo" | Set-Content teste\relatorio_mensal.txt
   ```

   To replay the shipped six instead, copy them from the three subfolders back to
   `teste\`: they get a second date prefix because the pattern is applied to the current
   name.
2. **Show the plan (simulation)**: `python organizador.py --json`. It prints JSON with
   the absolute folder path, `"dry_run": true`, `"total": 6` and a `"movimentos"` list.
   Nothing is moved and no log is written. Note that the JSON includes the folder's
   absolute path.
3. **See it in the window**: `python organizador.py`. The panel lists the same plan
   (`▸ PLANO — 6 ficheiro(s) · SIMULAÇÃO`), the checkbox "Modo simulação (não move
   ficheiros)" is ticked and the button reads `SIMULAR ▸`. `REVER PLANO` recalculates;
   `ESCOLHER ▸` lets you pick another folder **inside** `teste\` (anything else shows
   "Pasta fora da zona segura"). Untick the box to switch to real mode (button
   `ORGANIZAR ▸`); clicking it asks "Mover 6 ficheiro(s) dentro de ...? Nenhum ficheiro
   será apagado ou sobrescrito." before doing anything.
4. **Apply from the command line**: `python organizador.py --aplicar --json`. It prints
   `"dry_run": false`, `"total": 6` and the moves, for example:

   ```text
   "origem": "fatura_atlantico_papelaria.pdf", "destino": "faturas/<date>_faturas_fatura_atlantico_papelaria.pdf"
   "origem": "recibo_cafe_central.pdf",       "destino": "faturas/<date>_faturas_recibo_cafe_central.pdf"
   "origem": "contrato_prestacao_servicos.docx", "destino": "contratos/<date>_contratos_contrato_prestacao_servicos.docx"
   "origem": "proposta_comercial.docx",       "destino": "contratos/<date>_contratos_proposta_comercial.docx"
   "origem": "notas_reuniao.md",              "destino": "outros/<date>_outros_notas_reuniao.md"
   "origem": "relatorio_mensal.txt",          "destino": "outros/<date>_outros_relatorio_mensal.txt"
   ```

   `<date>` is each file's modification date (`YYYY-MM-DD`), normally the day you created
   them. The plan is printed as JSON with the destination using `/`
   (`type/file name`); the real folders are created as needed.
5. **Check the log**: `teste\organizador.log` now contains one block, appended, never
   overwritten:

   ```text
   [YYYY-MM-DD HH:MM:SS] APLICADO · 6 ficheiro(s)
     fatura_atlantico_papelaria.pdf  ->  faturas/<date>_faturas_fatura_atlantico_papelaria.pdf
     ...
   ```

   A simulation never creates or changes this log. With `--aplicar` and zero loose files
   no log is written either.

## Using it with your own files

- **Safety fence**: the folder must be `teste/` next to the script or a subfolder of it.
  Any other `--pasta` stops immediately with
  `Pasta fora da zona segura (<teste path>): <your path>` and exit code 1. In the window,
  the folder chooser shows "Por segurança, esta demo só atua dentro de:" and ignores the
  choice. The folder must already exist when using `--json`.
- **What is scanned**: only files directly in the chosen folder (top level). Subfolders
  are skipped, so when you run on `teste\` itself the files already inside `faturas/`,
  `contratos/` or `outros/` are never touched. If you point `--pasta` at a subfolder
  inside `teste\`, that subfolder becomes the working folder and its own top-level files
  are scanned. `organizador.log` and Windows shortcuts (`.lnk`) are skipped too.
- **Classification** — keywords in the file name (lowercase, substring of the name
  without extension) are checked first, then the extension:

  | Folder | Keywords | Extensions |
  |---|---|---|
  | `faturas` | `fatura`, `recibo`, `invoice`, `ft_` | `.pdf` |
  | `contratos` | `contrato`, `acordo`, `contract` | `.docx`, `.doc` |
  | `outros` | — | `.txt`, `.md`, `.csv`, `.xlsx`, `.png`, `.jpg`, `.jpeg` and anything else |

  For example `contrato_arrendamento.pdf` goes to `contratos` (keyword wins over
  extension) and `foto.png` goes to `outros`. File contents are never read.
- **New name**: `YYYY-MM-DD_<type>_<slug><ext>`. The date comes from the file's
  modification time (local time). The slug comes from the original name without
  extension: accents removed, characters other than letters, digits, `.`, `-`, `_`
  replaced by `_`, leading/trailing `._` removed, cut to 70 characters, `ficheiro` if
  empty. The extension is lowercased.
- **No collisions**: if the destination exists or was already claimed in the same run,
  `_2`, `_3`, ... is added before the extension. Right before each rename the app checks
  the destination again and refuses to overwrite it; nothing is ever deleted.
- **Flags**:

  | Flag | Effect |
  |---|---|
  | `--pasta PATH` | Folder to work on (default: `teste` next to the script); must exist and be inside the fence |
  | `--simular` | Plan only, never writes (default) |
  | `--aplicar` | Really move files inside the folder and append to `organizador.log` |
  | `--json` | No window: print the plan/result as JSON and exit |
  | `--marker FILE` | Window mode only: after a run, save JSON with the window rectangle, `dry_run`, the folder's absolute path and the moves. Do not share this file |
  | `--autoclose N` | Window mode: close N seconds after a run finishes |
  | `--auto-demo` | Window mode only: switches to real mode and runs on the chosen folder after about 0.7 s without asking for confirmation (made for screenshots; it really moves files) |

  `--simular` and `--aplicar` cannot be combined (argument error, exit code 2).
  `--marker` is ignored with `--json`.
- **Testing with your own files**: copy them to the top level of `teste\`, run `--json`
  to review the plan, then `--aplicar --json` (or use the window). When you work on
  `teste\`, files inside its subfolders are left alone. For a folder outside `teste\`,
  ask for a version built for that folder: the fence is fixed in this demo on purpose.

## Privacy & safety

- Demo C makes no network requests at all: standard library only, no HTTP client, no
  Ollama, no AI, no telemetry.
- All work is `rename` calls inside the allowed folder; new files are only the type
  subfolders and `organizador.log`. Nothing is deleted or overwritten.
- A simulation writes nothing at all, not even the log. Real moves are logged; if a move
  fails part-way, the moves already done are still written to the log and the error is
  reported.
- In Docker, only `demos/C/teste` is mounted into the container, and the same fence
  applies.

## Troubleshooting

| What you see | What to do |
|---|---|
| `Pasta fora da zona segura (<path>): <path>` | `--pasta` points outside `teste\`. Use a folder inside `teste\`. |
| `FileNotFoundError` traceback with `--json` | The `--pasta` folder does not exist. Create it (inside `teste\`) or use an existing one. The window shows `Pasta não encontrada: ...` instead. |
| `error: argument --aplicar: not allowed with argument --simular` (exit 2) | Use only one of `--simular` or `--aplicar`. |
| Window warning "Por segurança, esta demo só atua dentro de:" | The chosen folder is outside `teste\`; pick a folder inside it. |
| `"erro": "registo falhou: ..."` in the `--json` output, exit 1 | The files were already moved, but `organizador.log` could not be written (for example a folder with that name, or no write permission). The moves are not undone; fix the cause and rerun. The window shows "Os ficheiros foram movidos, mas o registo falhou: ...". |
| `"erro"` and exit 1 after a failed move (window: `Erro: ...`) | A rename failed, for example a file is open in another program or the destination appeared. Files already moved stay moved and are logged; close the file and run again. |
| `"total": 0` / "Sem ficheiros para organizar nesta pasta." | There are no loose files at the top level (the shipped folder is already sorted). Copy files to the top level of `teste\`. |
| The window does not open | Install Python with Tkinter from python.org, or use `--json`. |

## Good to know

- It is a one-shot organiser, not a background watcher: nothing happens until you click
  the button or run the script.
- Classification is by file name keywords and extension only, with three destination
  folders. It does not open files, read their content or use AI.
- The demo files, names and dates are synthetic.
- A customised version can target your own folders and rules and be adjusted to your
  naming convention.

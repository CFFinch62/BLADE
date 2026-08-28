# Blade IDE

![Blade IDE banner](blade_banner.svg)

A lightweight PyQt6 IDE for BASIC, built on the Base IDE skeleton.

## Features
- Top menu bar (File, Edit, View, Theme, Help)
- Toolbar, including an **Interpreter** picker for choosing the BASIC backend
- Left file browser with bookmarks (shown by folder name, not full path; right-click to remove) and a right-click New File/New Folder/Rename/Delete menu on the tree
- Tabbed editor area with line numbers, current-line highlight, and BASIC syntax highlighting
- Full Edit menu: Undo, Redo, Cut, Copy, Paste, Find/Replace (Ctrl+F), Indent/Dedent Selection,
  Comment Selection, and Preferences (Ctrl+,) for editor, console, and theme settings
- Console/terminal panel that runs scripts with the selected backend, with an input
  line wired to the running process's stdin
- Status bar with cursor position
- Generic open/save workflow with error dialogs on failure
- Documentation pane (View → Toggle Documentation) for reference docs staged in `docs/`, and 16 built-in themes (Theme menu or Preferences → Theme)
- Window size, splitter layout, theme, and chosen interpreter persisted across restarts

## Requirements
At least one supported BASIC backend on `PATH`:
- **Yabasic** (default, interpreted) — `sudo apt install yabasic`
- **FragBASIC** (interpreted) — a standalone, dependency-free educational
  BASIC interpreter. Install it from `LANGUAGES/BASIC` (`pip install -e .`
  from that project, or `pip install -e .[dev]` for its test suite too) so
  the `fragbasic` command is on `PATH`.

## Interpreter backends
`app/basic_language.py` supports multiple pluggable backends behind the
toolbar's "Interpreter:" combo box. Yabasic and FragBASIC ship today. To add
another (e.g. **FreeBASIC**, once `fbc` is installed — it isn't packaged in
apt and needs a manual download from the FreeBASIC releases page), register
it in the `BACKENDS` dict:

```python
"freebasic": BasicBackend(
    key="freebasic", label="FreeBASIC", command="fbc",
    mode="compile",
    compile_args=lambda source, exe: [str(source), "-o", str(exe)],
),
```
Both execution shapes — `mode="interpret"` (run directly) and
`mode="compile"` (compile, then run the resulting binary) — are already
implemented, so registering a new backend is normally the only change needed.

## Run
```bash
cd "/home/chuck/Dropbox/Programming/Languages_and_Code/Programming_Projects/Programming_Tools/IDES/IDE_Suite 2/BLADE"
./run.sh
```
`run.sh` creates `venv/` and installs requirements automatically (via
`setup.sh`) on first run, then launches the app. Run `./setup.sh` directly
if you just want to (re)provision the environment without launching.

## Build a standalone binary
```bash
source venv/bin/activate
python build.py
```
Produces a self-contained app in `dist/BLADE/` via PyInstaller (see `build.py`
and the generated `BLADE.spec`). Note this only bundles the IDE itself — the
end user still needs a BASIC backend installed and on `PATH`.

## BASIC support
- `create_highlighter` — regex-rule highlighter for keywords, builtins, strings,
  numbers, and comments (`REM` and `'`).
- `run` — writes the editor's contents to a temp `.bas` file and executes it
  with the selected backend via `QProcess`, streaming stdout/stderr to the
  console as they arrive.
- `handle_input` — forwards text typed into the console's input line to the
  running process's stdin, so `INPUT` works interactively.
- `create_toolbar_widget` — adds the "Interpreter:" combo box; the choice is
  persisted via `QSettings` across restarts.

## Documentation pane
A tabbed, "DOCUMENTATION"-labeled reader sits at the far right of the
window, always full height, independently resizable, toggled from
**View → Toggle Documentation**. It loads every plain text, Markdown, or
HTML file already staged in `docs/` automatically the first time it's
shown, so there's nothing to hunt for; double-clicking a specific one in
the file browser opens (or focuses) just that tab instead of an editor
tab. If `docs/` is empty, a dialog says so instead of opening a blank
panel.

## Themes
Themes are JSON files in `themes/`, picked from the Theme menu or Edit →
Preferences → Theme. Drop your own `<name>.json` into
`~/.config/blade_ide/themes/` to add a custom one — any color field you
don't specify falls back to the Dark theme's value.

## License
MIT — see [LICENSE](LICENSE).

"""BASIC LanguageProvider: syntax highlighting and script execution for Blade IDE.

Supports pluggable interpreter/compiler backends via a toolbar combo box.
Yabasic (interpreted) ships by default. To add another backend — e.g.
FreeBASIC, which compiles a binary and then runs it — register an entry in
BACKENDS with mode="compile" and a compile_args callable; the "interpret"
and "compile" execution shapes are both already implemented below (see
_run_interpreted / _run_compiled), so no other code should need to change.

    "freebasic": BasicBackend(
        key="freebasic", label="FreeBASIC", command="fbc",
        mode="compile",
        compile_args=lambda source, exe: [str(source), "-o", str(exe)],
    ),
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import QProcess, QSettings
from PyQt6.QtGui import QTextDocument
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QWidget

from app.language import LanguageProvider
from app.syntax import HighlightRule, RuleBasedHighlighter, keyword_rule
from app.themes import SyntaxColors

BASIC_KEYWORDS = [
    "and", "or", "not", "if", "then", "else", "elsif", "endif", "fi", "for", "to",
    "step", "next", "while", "wend", "do", "loop", "until", "goto", "gosub",
    "return", "sub", "endsub", "function", "endfunction", "dim", "let", "print",
    "input", "read", "data", "restore", "end", "stop", "true", "false", "local",
    "static", "open", "close", "as", "switch", "case", "default", "endswitch",
    "break", "continue", "import", "export", "bind",
]

BASIC_BUILTINS = [
    "len", "left$", "right$", "mid$", "str$", "val", "chr$", "asc", "int",
    "abs", "sqr", "sin", "cos", "tan", "rnd", "peek", "poke", "call",
]


def _basic_rules() -> List[HighlightRule]:
    return [
        keyword_rule(BASIC_KEYWORDS, "keyword"),
        keyword_rule(BASIC_BUILTINS, "builtin"),
        HighlightRule(re.compile(r"\b\d+\.?\d*\b"), "number"),
        HighlightRule(re.compile(r'"(?:\\.|[^"\\])*"'), "string"),
        HighlightRule(re.compile(r"(?i)\brem\b.*"), "comment"),
        HighlightRule(re.compile(r"'.*"), "comment"),
    ]


class BasicHighlighter(RuleBasedHighlighter):
    def __init__(self, document: QTextDocument, syntax_colors: SyntaxColors):
        super().__init__(document, syntax_colors, _basic_rules())


@dataclass(frozen=True)
class BasicBackend:
    key: str
    label: str
    command: str
    mode: str  # "interpret" or "compile"
    run_args: Optional[Callable[[Path], List[str]]] = None
    compile_args: Optional[Callable[[Path, Path], List[str]]] = None


BACKENDS: Dict[str, BasicBackend] = {
    "yabasic": BasicBackend(
        key="yabasic", label="Yabasic", command="yabasic",
        mode="interpret", run_args=lambda source: [str(source)],
    ),
    "fragbasic": BasicBackend(
        key="fragbasic", label="FragBASIC", command="fragbasic",
        mode="interpret", run_args=lambda source: [str(source)],
    ),
}

DEFAULT_BACKEND = "yabasic"


class BasicLanguageProvider(LanguageProvider):
    """Runs BASIC scripts with a selectable interpreter/compiler backend."""

    def __init__(self):
        self._settings = QSettings("BladeIDE", "Blade IDE")
        saved = self._settings.value("basic/backend", DEFAULT_BACKEND)
        self._backend_key = saved if saved in BACKENDS else DEFAULT_BACKEND
        self._process: Optional[QProcess] = None
        self._temp_path: Optional[Path] = None
        self._exe_path: Optional[Path] = None

    @property
    def name(self) -> str:
        return "BASIC"

    @property
    def file_extensions(self) -> List[str]:
        return [".bas"]

    def create_highlighter(self, document: QTextDocument, syntax_colors: SyntaxColors) -> BasicHighlighter:
        return BasicHighlighter(document, syntax_colors)

    def create_toolbar_widget(self, parent: QWidget) -> QWidget:
        container = QWidget(parent)
        layout = QHBoxLayout(container)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(QLabel("Interpreter:"))

        combo = QComboBox(container)
        for backend in BACKENDS.values():
            combo.addItem(backend.label, backend.key)
        index = combo.findData(self._backend_key)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.currentIndexChanged.connect(lambda idx: self._set_backend(combo.itemData(idx)))
        layout.addWidget(combo)
        return container

    def _set_backend(self, key: str) -> None:
        if key in BACKENDS:
            self._backend_key = key
            self._settings.setValue("basic/backend", key)

    def run(self, source: str, terminal) -> None:
        self._stop_process()
        backend = BACKENDS[self._backend_key]

        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".bas", delete=False, encoding="utf-8")
        tmp.write(source)
        tmp.close()
        self._temp_path = Path(tmp.name)

        if backend.mode == "compile":
            self._run_compiled(backend, terminal)
        else:
            self._run_interpreted(backend, terminal)

    def _run_interpreted(self, backend: BasicBackend, terminal) -> None:
        process = QProcess()
        process.setProgram(backend.command)
        process.setArguments(backend.run_args(self._temp_path))
        self._wire_process(process, terminal)
        self._process = process
        process.start()

    def _run_compiled(self, backend: BasicBackend, terminal) -> None:
        exe_path = self._temp_path.with_suffix("")
        self._exe_path = exe_path

        compiler = QProcess()
        compiler.setProgram(backend.command)
        compiler.setArguments(backend.compile_args(self._temp_path, exe_path))
        compiler.readyReadStandardOutput.connect(lambda: self._forward_output(compiler, terminal))
        compiler.readyReadStandardError.connect(lambda: self._forward_error(compiler, terminal))
        compiler.errorOccurred.connect(lambda _err: terminal.write(f"[error] {compiler.errorString()}"))
        compiler.finished.connect(lambda code, _status: self._on_compile_finished(code, exe_path, terminal))
        self._process = compiler
        compiler.start()

    def _on_compile_finished(self, exit_code: int, exe_path: Path, terminal) -> None:
        if exit_code != 0 or not exe_path.exists():
            terminal.write(f"\n[Compile failed with code {exit_code}]")
            self._cleanup_temp_files()
            self._process = None
            return

        process = QProcess()
        process.setProgram(str(exe_path))
        self._wire_process(process, terminal)
        self._process = process
        process.start()

    def _wire_process(self, process: QProcess, terminal) -> None:
        process.readyReadStandardOutput.connect(lambda: self._forward_output(process, terminal))
        process.readyReadStandardError.connect(lambda: self._forward_error(process, terminal))
        process.finished.connect(lambda code, _status: self._on_finished(code, terminal))
        process.errorOccurred.connect(lambda _err: terminal.write(f"[error] {process.errorString()}"))

    def handle_input(self, text: str, terminal) -> None:
        if self._process is not None and self._process.state() == QProcess.ProcessState.Running:
            self._process.write((text + "\n").encode("utf-8"))
        else:
            terminal.write("[No running process to receive input]")

    def _forward_output(self, process: QProcess, terminal) -> None:
        data = bytes(process.readAllStandardOutput().data())
        if data:
            terminal.write(data.decode("utf-8", errors="replace").rstrip("\n"))

    def _forward_error(self, process: QProcess, terminal) -> None:
        data = bytes(process.readAllStandardError().data())
        if data:
            terminal.write(data.decode("utf-8", errors="replace").rstrip("\n"))

    def _on_finished(self, exit_code: int, terminal) -> None:
        terminal.write(f"\n[Process exited with code {exit_code}]")
        self._cleanup_temp_files()
        self._process = None

    def _stop_process(self) -> None:
        if self._process is not None:
            self._process.kill()
            self._process.waitForFinished(1000)
            self._process = None
        self._cleanup_temp_files()

    def _cleanup_temp_files(self) -> None:
        if self._temp_path is not None and self._temp_path.exists():
            self._temp_path.unlink(missing_ok=True)
        self._temp_path = None
        if self._exe_path is not None and self._exe_path.exists():
            self._exe_path.unlink(missing_ok=True)
        self._exe_path = None

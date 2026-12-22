import importlib.metadata
import signal

from typer.testing import CliRunner

from pianoize import cli
from pianoize.cli import app


def test_version() -> None:
    result = CliRunner().invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.stdout.strip() == f"pianoize {importlib.metadata.version('pianoize')}"


def test_stop_without_sighup(monkeypatch):
    calls = []
    monkeypatch.delattr(signal, "SIGHUP", raising=False)
    monkeypatch.setattr(signal, "signal", lambda sig, handler: calls.append((sig, handler)))
    cli._stop_on_signals()
    assert calls == [(signal.SIGTERM, signal.default_int_handler)]


def test_stop_with_sighup(monkeypatch):
    calls = []
    hup = getattr(signal, "SIGHUP", object())
    monkeypatch.setattr(signal, "SIGHUP", hup, raising=False)
    monkeypatch.setattr(signal, "signal", lambda sig, handler: calls.append((sig, handler)))
    cli._stop_on_signals()
    assert calls == [
        (signal.SIGTERM, signal.default_int_handler),
        (hup, signal.default_int_handler),
    ]

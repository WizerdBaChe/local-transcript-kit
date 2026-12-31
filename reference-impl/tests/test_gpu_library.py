"""I-31: `gpu-library-missing`, a measured engine failure code (user report 2026-12-15).

On a machine with no CUDA toolkit the model loads, the first decode dies because
ctranslate2 cannot load NVIDIA's cuBLAS file, and the failure read as `crashed`
(or, on an 8 GB card with the model already in it, as `out-of-memory`: 3,087,284,237
bytes of weights against 2,992,635,904 free, measured 2026-12-31 -- wrong advice,
since closing programs fixes nothing).

The end-to-end cases run the REAL `sidecar.py` in a child, against a stand-in
`faster_whisper`/`ctranslate2` pair, so the file that is asked for can be made absent
or present without touching this machine's CUDA install. Each case makes the memory
reading say "too little" as well, so the asserted value (the code) shows which of the
two measurements wins on both sides.
"""
import ast
import json
import os
import pathlib
import subprocess
import sys

import pytest

from fixtures import stub_decode
from ltm.agentapi import verbs
from ltm.engine import contract, sidecar
from ltm.ui import cli, gpu_state, serve

HERE = pathlib.Path(__file__).resolve().parent
STUB = str(HERE / "fixtures" / "stub_sidecar.py")
CODE = "gpu-library-missing"
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="the engine asks for a .dll by name")

HARNESS = """
import sys
sys.path[:0] = [{fakes!r}, {engine!r}]
import sidecar
sidecar.free_gpu_bytes = lambda: 1          # less than the weights: out-of-memory is true too
sys.exit(sidecar.main([]))
"""


def _fake_engine(where: pathlib.Path, library: str, error: str) -> pathlib.Path:
    (where / "ctranslate2").mkdir(parents=True)
    (where / "ctranslate2" / "__init__.py").write_text(
        "def get_cuda_device_count(): return 1\n", encoding="utf-8")
    (where / "ctranslate2" / "ctranslate2.dll").write_bytes(b"\0\0" + library.encode() + b"\0\0")
    (where / "faster_whisper.py").write_text(
        "class WhisperModel:\n"
        "    supported_languages = ['en']\n"
        "    model = None\n"
        "    def __init__(self, *a, **k): pass\n"
        f"    def transcribe(self, *a, **k): raise {error}('Library is not found or cannot be loaded')\n",
        encoding="utf-8")
    return where


def _failed_child(tmp_path, library: str, *, device="auto", error="RuntimeError", on_path=None):
    fakes = _fake_engine(tmp_path / "fakes", library, error)
    weights = tmp_path / "weights"
    weights.mkdir()
    (weights / "model.bin").write_bytes(b"0123456789")
    env = dict(os.environ)
    if on_path:
        env["PATH"] = f"{on_path}{os.pathsep}{env['PATH']}"
    request = contract.EngineRequest(audio="x.wav", model_path=str(weights), device=device,
                                     duration_seconds=4.0,
                                     # the file channel: on the other one the end of
                                     # this child's stdin IS a cancel, and it can win
                                     progress_path=str(tmp_path / "events.jsonl"),
                                     cancel_path=str(tmp_path / "cancel"))
    r = subprocess.run([sys.executable, "-c", HARNESS.format(
                            fakes=str(fakes), engine=str(pathlib.Path(sidecar.__file__).parent))],
                       input=request.to_line().encode(), capture_output=True, timeout=60, env=env)
    events = [json.loads(line) for line in
              (tmp_path / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    return [e["code"] for e in events if e["ev"] == "error"], r.stderr.decode("utf-8", "replace")


@windows_only
def test_a_missing_library_has_its_own_code_and_the_log_names_the_file(tmp_path):
    codes, log = _failed_child(tmp_path, "cublas64_99.dll")
    assert codes == [CODE]
    assert "cublas64_99.dll" in log.split("Library is not found", 1)[1]


@windows_only
def test_a_library_that_loads_is_not_reported_missing(tmp_path):
    """The other half: same failure, same words in the message, the file is there."""
    there = tmp_path / "bin"
    there.mkdir()
    system = pathlib.Path(os.environ["SystemRoot"], "System32", "version.dll")
    (there / "cublas64_98.dll").write_bytes(system.read_bytes())
    codes, _ = _failed_child(tmp_path, "cublas64_98.dll", on_path=there)
    assert codes == ["out-of-memory"]


@windows_only
def test_a_processor_decode_and_another_kind_of_error_are_not_this(tmp_path):
    on_cpu, _ = _failed_child(tmp_path / "a", "cublas64_99.dll", device="cpu")
    other, _ = _failed_child(tmp_path / "b", "cublas64_99.dll", error="TypeError")
    assert CODE not in on_cpu + other
    assert len(on_cpu) == len(other) == 1


def test_not_determined_is_not_missing(tmp_path):
    """An engine that names no such file, or cannot be read, establishes nothing."""
    (tmp_path / "ctranslate2.dll").write_bytes(b"no library named here")
    assert sidecar.gpu_libraries(tmp_path) is None
    assert sidecar.gpu_libraries(tmp_path / "absent") is None
    assert sidecar.gpu_library_missing(RuntimeError("cublas64_12.dll is not found"), True, None) is False


def test_the_classifier_never_reads_the_message():
    src = pathlib.Path(sidecar.__file__).read_text(encoding="utf-8")
    fn, = [n for n in ast.parse(src).body
           if isinstance(n, ast.FunctionDef) and n.name == "gpu_library_missing"]
    names = {n.func.id for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    attrs = {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
    assert names <= {"isinstance", "bool"} and "args" not in attrs


# --- what each face says ---------------------------------------------------

READING = {"missing": ["cublas64_12.dll"], "engine_dir": r"C:\it's here\ctranslate2",
           "packages_dir": r"C:\it's here"}


def test_the_install_step_names_the_package_and_both_folders():
    steps = gpu_state.install_steps(READING, python=r"C:\rt\python.exe")
    assert steps == [
        r"& 'C:\rt\python.exe' -m pip install nvidia-cublas-cu12",
        r"Get-ChildItem -LiteralPath 'C:\it''s here\nvidia\cublas\bin' -Filter cublas*.dll | "
        r"Copy-Item -Destination 'C:\it''s here\ctranslate2'"]
    assert gpu_state.install_steps({**READING, "missing": []}) == []
    assert gpu_state.install_steps(None) == []


@windows_only
def test_the_copy_line_works_in_a_folder_powershell_could_misread(tmp_path):
    home = tmp_path / "kit [v1] it's \u2019here"
    source, target = home / "nvidia" / "cublas" / "bin", home / "ctranslate2"
    source.mkdir(parents=True)
    target.mkdir()
    for name in ("cublas64_12.dll", "cublasLt64_12.dll", "nvblas64_12.dll"):
        (source / name).write_bytes(b"x")
    line = gpu_state.install_steps({"missing": ["cublas64_12.dll"], "engine_dir": str(target),
                                    "packages_dir": str(home)})[1]
    script = tmp_path / "copy.ps1"
    script.write_text(line, encoding="utf-8-sig")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                   stdin=subprocess.DEVNULL, check=True, timeout=60)
    assert sorted(p.name for p in target.iterdir()) == ["cublas64_12.dll", "cublasLt64_12.dll"]


@windows_only
def test_the_command_reads_the_speech_interpreter_for_real(tmp_path, monkeypatch, capsys):
    """Nothing replaced but the engine package: child, JSON and both outputs."""
    fakes = _fake_engine(tmp_path / "\u8a9e\u97f3", "cublas64_99.dll", "RuntimeError")
    monkeypatch.setenv("PYTHONPATH", str(fakes))
    monkeypatch.setenv(contract.SIDECAR_PYTHON_VAR, sys.executable)
    monkeypatch.setattr(gpu_state, "_query_windows", lambda: "[]")
    assert gpu_state.main() == 0
    out = capsys.readouterr().out
    assert out.isascii(), "a pipe on another code page must still get the reading"
    libraries = json.loads(out)["libraries"]
    assert (libraries["determined"], libraries["missing"]) == (True, ["cublas64_99.dll"])
    assert str(fakes / "ctranslate2") in libraries["install"][1]
    assert gpu_state.main(["--steps"]) == 0
    assert libraries["install"][1] in capsys.readouterr().out.replace("  Get-", "Get-")


@windows_only
def test_a_file_that_is_there_and_refused_is_not_missing(tmp_path, monkeypatch):
    fakes = _fake_engine(tmp_path / "fakes", "cublas64_97.dll", "RuntimeError")
    (tmp_path / "cublas64_97.dll").write_bytes(b"MZ not a library")
    monkeypatch.syspath_prepend(str(fakes))
    monkeypatch.delitem(sys.modules, "ctranslate2", raising=False)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    assert sidecar.missing_gpu_libraries() is None
    sys.modules.pop("ctranslate2", None)


def test_a_library_that_loads_on_the_second_look_is_said_so():
    said = " ".join(gpu_state.library_advice({**READING, "missing": []}))
    assert "nothing to install" in said and "could not be read" not in said


def test_the_reading_is_none_when_the_interpreter_cannot_answer(monkeypatch):
    monkeypatch.setenv(contract.SIDECAR_PYTHON_VAR, str(HERE / "no-such-python.exe"))
    assert gpu_state.gpu_libraries() is None


def _cli(tmp_path, monkeypatch, capsys, reading):
    monkeypatch.setenv(contract.MODEL_DIR_VAR, str(stub_decode.fake_weights(tmp_path / "weights")))
    monkeypatch.setenv(contract.SIDECAR_PYTHON_VAR, sys.executable)
    monkeypatch.setenv("LTM_STUB", json.dumps({**stub_decode.DECODE, "no_library": True}))
    monkeypatch.setitem(cli.VERBS, "decode", lambda ctx, **kw: verbs.decode(
        ctx, duration_seconds=stub_decode.DURATION, script=STUB, python=None, **kw))
    monkeypatch.setattr(gpu_state, "gpu_libraries", lambda: reading)
    audio = tmp_path / "rec.m4a"
    audio.write_bytes(b"not really audio")
    root = str(tmp_path / "TranscriptDesk")
    assert cli.main(["--root", root, "--json", "intake", str(audio)]) == 0
    return root, json.loads(capsys.readouterr().out)["run"]


@pytest.mark.parametrize("reading", [READING, None])
def test_the_person_is_told_what_is_missing_and_what_to_run(tmp_path, monkeypatch, capsys, reading):
    root, run = _cli(tmp_path, monkeypatch, capsys, reading)
    assert cli.main(["--root", root, "decode", run]) == 2
    err = capsys.readouterr().err
    assert CODE in err and "cuBLAS" in err and "--device cpu" in err
    if reading:
        assert "cublas64_12.dll" in err
        assert "-m pip install nvidia-cublas-cu12" in err and "Copy-Item" in err
    else:
        assert "pip install" not in err and "python -m ltm.ui.gpu_state --steps" in err


def test_the_agent_gets_the_code_and_no_prose(tmp_path, monkeypatch, capsys):
    root, run = _cli(tmp_path, monkeypatch, capsys, READING)
    assert cli.main(["--root", root, "--json", "decode", run]) == 2
    out = json.loads(capsys.readouterr().out)
    assert (out["code"], out["subject"]) == ("engine-failed", CODE)


def test_the_page_has_a_sentence_for_it():
    assert CODE in serve.DECODE_SUBJECTS
    said = serve.DECODE_SUBJECTS[CODE]
    assert "ltm.ui.gpu_state --steps" in said and "--device cpu" in said

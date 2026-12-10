"""I-21: `out-of-memory`, a measured engine failure code (user 2026-12-09).

Before it, a machine with no memory left for the model read as `crashed`, the
same as the product being broken: 「這樣才是可維修，不能靜默失效」.

The classifier's positive input is I-21's own measurement: the large-v3 weights
file (3,087,284,237 bytes, `runtime/models/faster-whisper-large-v3/model.bin`)
against the 2.4 GB of commit left that day (86.8 of 89.2 GB committed). The
negative is the same weights against this machine's 11.8 GB free on 2026-12-09.
The asserted value is the code, recorded on both sides; the wording control shows
a message that SAYS out of memory decides nothing.
"""
import ast
import json
import pathlib
import sys

from fixtures import stub_decode
from ltm.agentapi import verbs
from ltm.engine import contract, sidecar
from ltm.ui import cli, gpu_state, serve

LARGE_V3 = 3_087_284_237
I21_FREE = int(2.4 * 2**30)
TODAY_FREE = int(11.8 * 2**30)
HERE = pathlib.Path(__file__).resolve().parent
STUB = str(HERE / "fixtures" / "stub_sidecar.py")


def test_i21_numbers_are_out_of_memory_and_todays_are_not():
    err = RuntimeError("mkl_malloc: failed to allocate memory")
    assert sidecar.out_of_memory(err, LARGE_V3, I21_FREE) is True
    assert sidecar.out_of_memory(err, LARGE_V3, TODAY_FREE) is False


def test_the_type_counts_and_the_wording_does_not():
    assert sidecar.out_of_memory(MemoryError(), None, None) is True
    # says "out of memory", but the machine has room: not this code
    assert sidecar.out_of_memory(RuntimeError("CUDA out of memory"), LARGE_V3, TODAY_FREE) is False
    # nothing measurable: not determined, so `crashed` as before
    assert sidecar.out_of_memory(RuntimeError("x"), None, TODAY_FREE) is False
    assert sidecar.out_of_memory(RuntimeError("x"), LARGE_V3, None) is False


def test_the_classifier_never_reads_the_message_and_the_handler_calls_it():
    src = pathlib.Path(sidecar.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "out_of_memory"]
    assert len(fn) == 1
    body = "\n".join(ast.get_source_segment(src, s) or "" for s in fn[0].body
                     if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)))
    for tell in ("str(exc", ".args", "message", "startswith", ".lower()", "in str("):
        assert tell not in body, f"{tell!r} reads the exception's wording (INV-14)"
    called = {n.func.id for h in ast.walk(tree) if isinstance(h, ast.ExceptHandler)
              for n in ast.walk(h) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert {"out_of_memory", "measure_memory", "compute_unsupported"} <= called


def test_this_machine_can_be_measured():
    weights = pathlib.Path(contract.model_dir())
    need, free = sidecar.measure_memory("cpu", weights)
    if sys.platform == "win32":
        assert free is not None and free > 0
    if (weights / "model.bin").exists():
        assert need == (weights / "model.bin").stat().st_size


def test_the_code_is_in_the_closed_set():
    assert "out-of-memory" in contract.EngineFailure.CODES
    contract.EngineFailure(code="out-of-memory")


def _oom_cli(tmp_path, monkeypatch):
    weights = stub_decode.fake_weights(tmp_path / "weights")
    monkeypatch.setenv(contract.MODEL_DIR_VAR, str(weights))
    monkeypatch.setenv(contract.SIDECAR_PYTHON_VAR, sys.executable)
    monkeypatch.setenv("LTM_STUB", json.dumps({**stub_decode.DECODE, "oom": True}))

    def via_stub(ctx, **kw):
        return verbs.decode(ctx, duration_seconds=stub_decode.DURATION, script=STUB,
                            python=None, **kw)

    monkeypatch.setitem(cli.VERBS, "decode", via_stub)
    monkeypatch.setattr(gpu_state, "_query_windows", lambda: "[]")
    audio = tmp_path / "rec.m4a"
    audio.write_bytes(b"not really audio")
    root = str(tmp_path / "TranscriptDesk")
    assert cli.main(["--root", root, "--json", "intake", str(audio)]) == 0
    return root


def test_the_person_is_told_what_to_free_and_how_much_is_free_now(tmp_path, monkeypatch, capsys):
    root = _oom_cli(tmp_path, monkeypatch)
    run = json.loads(capsys.readouterr().out)["run"]
    assert cli.main(["--root", root, "decode", run]) == 2
    err = capsys.readouterr().err
    assert "out-of-memory" in err and "Close programs" in err
    assert "now: graphics card running; free memory" in err


def test_the_agent_gets_the_code_and_no_prose(tmp_path, monkeypatch, capsys):
    root = _oom_cli(tmp_path, monkeypatch)
    run = json.loads(capsys.readouterr().out)["run"]
    assert cli.main(["--root", root, "--json", "decode", run]) == 2
    out = json.loads(capsys.readouterr().out)
    assert (out["code"], out["subject"]) == ("engine-failed", "out-of-memory")


def test_the_page_says_it_in_words_instead_of_the_generic_failure():
    script = serve.decode_script()
    assert "did not have enough free memory to load or run the speech model" in script
    assert "SUBJECTS[subject]" in script and "s.subject" in script

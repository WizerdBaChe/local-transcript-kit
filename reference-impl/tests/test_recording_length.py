"""One length for a recording and its language-slot grid.

`ffprobe` reads what an MP4 container declares; the sidecar cuts its 30 s slots
from the samples it decodes. When the two fell in different slots, `decode`
refused the recording ("the audio side covers 667 slots and this recording has
666", 2026-12-06).

The media here is built by `ffmpeg` and measured by the real `ffprobe`. The
engine is the stub, told the length `ffmpeg` decodes out of the same file, which
is what the sidecar's `decode_audio` returned on these shapes (PyAV 17.0.0,
checked 2026-12-30).
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

import pytest

from fixtures import stub_decode
from ltm.agentapi import verbs
from ltm.core import model
from ltm.detect import langmap
from ltm.engine import contract, runner, sidecar

STUB = pathlib.Path(__file__).parent / "fixtures" / "stub_sidecar.py"
TONE = "sine=frequency=440:sample_rate=16000:duration="


def _ffmpeg(*args: str) -> bytes:
    if not shutil.which("ffmpeg") or not shutil.which(runner.FFPROBE):
        pytest.skip("ffmpeg/ffprobe not on PATH: the media was not built")
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *args],
                          check=True, capture_output=True).stdout


def _samples(path: pathlib.Path) -> int:
    pcm = _ffmpeg("-i", str(path), "-f", "s16le", "-ac", "1", "-ar",
                  str(sidecar.SAMPLE_RATE), "-")
    return len(pcm) // 2


def _edit_list(tmp_path: pathlib.Path) -> pathlib.Path:
    """An AAC `.m4a` whose edit list trims the end of the last frame: declared
    60.995 s, decoded 61.056 s."""
    out = tmp_path / "edit-list.m4a"
    _ffmpeg("-f", "lavfi", "-i", TONE + "60.995", "-c:a", "aac", str(out))
    return out


def _short_stamps(tmp_path: pathlib.Path) -> pathlib.Path:
    """AAC frames of 1024 samples stamped as 1000: the shape of the DASH-joined
    lecture recording (1023 and 1008), exaggerated to show in 62 seconds."""
    src, out = tmp_path / "src.m4a", tmp_path / "short-stamps.m4a"
    _ffmpeg("-f", "lavfi", "-i", TONE + "62", "-c:a", "aac", str(src))
    _ffmpeg("-i", str(src), "-c", "copy", "-bsf:a",
            "setts=pts=N*1000:dts=N*1000:duration=1000", str(out))
    return out


def _decode(tmp_path, monkeypatch, media, *, decoded: float, slots: int):
    monkeypatch.setenv(contract.MODEL_DIR_VAR,
                       str(stub_decode.fake_weights(tmp_path / "weights")))
    monkeypatch.setenv(contract.SIDECAR_PYTHON_VAR, sys.executable)
    monkeypatch.setenv("LTM_STUB", json.dumps(
        {"segments": 2, "gap": 0.01, "engine_duration": decoded,
         "slot_langs": ["zh"] * slots}))
    ctx = verbs.Context(root=tmp_path / "root")
    run = verbs.intake(ctx, path=str(media)).run
    return verbs.decode(ctx, run=run, python=None, script=str(STUB))


@pytest.mark.parametrize("build", [_edit_list, _short_stamps])
def test_a_container_that_declares_too_little_is_accepted(
        build, tmp_path, monkeypatch):
    media = build(tmp_path)
    probed = runner.probe_duration(str(media))
    samples = _samples(media)
    decoded = samples / sidecar.SAMPLE_RATE
    slots = sidecar.slot_count(samples)
    # The fixture is only worth something if the two lengths disagree on slots.
    assert (langmap.slot_count(probed), slots) == (2, 3), (probed, decoded)

    got = _decode(tmp_path, monkeypatch, media, decoded=decoded, slots=slots)

    assert got.duration == pytest.approx(decoded)
    assert got.counts["slots"] == 3.0


def test_the_same_sound_as_flac_passes(tmp_path, monkeypatch):
    media = tmp_path / "same.flac"
    _ffmpeg("-i", str(_edit_list(tmp_path)), "-c:a", "flac", str(media))
    samples = _samples(media)
    got = _decode(tmp_path, monkeypatch, media,
                  decoded=samples / sidecar.SAMPLE_RATE,
                  slots=sidecar.slot_count(samples))
    assert got.counts["slots"] == 3.0


def test_a_grid_with_too_few_slots_is_still_refused(tmp_path, monkeypatch):
    """A partial pass: three slots of audio decoded, two measured."""
    media = _short_stamps(tmp_path)
    decoded = _samples(media) / sidecar.SAMPLE_RATE
    with pytest.raises(model.ModelError, match="covers 2 slots .* has 3"):
        _decode(tmp_path, monkeypatch, media, decoded=decoded, slots=2)


def test_audio_that_stops_before_the_containers_end_is_still_refused(
        tmp_path, monkeypatch):
    """The container declares 61 s (three slots) and only 30 s decode: a damaged or
    cut-off file must not come out as a finished 30-second transcript."""
    media = tmp_path / "whole.flac"
    _ffmpeg("-f", "lavfi", "-i", TONE + "61", "-c:a", "flac", str(media))
    with pytest.raises(model.ModelError, match="covers 1 slots .* has 3"):
        _decode(tmp_path, monkeypatch, media, decoded=30.0, slots=1)


@pytest.mark.parametrize("probed, decoded, want", [
    (19975.096, 19988.757, 19988.757),      # the recording of 2026-12-06
    (61.0, 30.0, 61.0),                     # fewer samples: the probe stands
    (60.0, 60.0, 60.0),
    (60.0, None, 60.0),                     # the child said nothing
    (60.0, float("nan"), 60.0),             # `json.loads` accepts both
    (60.0, float("inf"), 60.0),
    (None, 60.0, 60.0),
    (None, None, None),
])
def test_recording_length(probed, decoded, want):
    assert runner.recording_length(probed, decoded) == want

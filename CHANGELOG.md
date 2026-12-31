# Changelog

## v1.3.0 — 2026-12-31

Re-cut from the origin `local-transcript-maker` at commit `8c09402` (v1.2.0 was `04d8513`). 20 shipped files change
and 2 are added (`tests/test_gpu_library.py`, `tests/test_recording_length.py`), so `reference-impl/` now has 103
files (was 101).

- Fix: without NVIDIA's cuBLAS library the first GPU decode died as `crashed`, or, with the model already filling a
  small card, as `out-of-memory`. New engine failure code `gpu-library-missing`, decided by a measurement: the model
  went to the GPU, the exception is a `RuntimeError`, and Windows does not find the file the installed ctranslate2
  names. The CLI names the file and prints two PowerShell lines (`pip install nvidia-cublas-cu12`, then a copy into
  the ctranslate2 folder); the review page and `reference-impl/src/ltm/AGENTS.md` have their own entry. The library is
  not bundled and nothing is installed for you: the right build depends on the card. Reported by a user from a real
  install. Run end to end on a fresh install, one card (`verify/cublas_install_run.txt`).
- New: `python -m ltm.ui.gpu_state` reports the library under `libraries`, and `--steps` prints the advice in words.
  Its JSON is now ASCII, so a non-ASCII path survives a pipe on any code page.
- New: `health["maybe_translated"]` on `decode` and `counts["maybe_translated"]` on `show`: 1.0 when more than half of
  the recording is heard in one of Chinese/English and written in the other. The CLI and the review page say it in
  words. 0.0 is not a clean bill (`reference-impl/src/ltm/AGENTS.md` section 7).
- Fix: a file whose container declares less than the audio it holds was decoded and then refused. A run's `duration`
  is now the longer of `ffprobe`'s figure and the decoded samples'; a file that decodes to less is still refused.
- Fix (tests): with `TEMP` as an 8.3 short name five tests of `tests/test_ui_launch.py` failed and K1 with them; the
  tests compared two spellings of one folder. Reported by the same user.
- Tests: the check that no product file imports the speech sidecar missed `from ..engine import sidecar`; it now reads
  imported names. The shipped suite is 571 passed, 5 skipped (v1.2.0: 539); acceptance controls 6/6.
- `reference-impl/skill/SKILL.md`: `--json` and `--root` go before the verb; what to do when `ltm` is not on PATH
  (declared edit E5 replaces the author's path there); a first setting to try for a mixed English/Chinese meeting.
- Kit: `setup-runtime.ps1` ends by saying that an NVIDIA card also needs cuBLAS and how to check. What it installs is
  unchanged.
- Not changed, still open at the origin: the `--json` refusal carries only `code` and `subject`, and the CLI's
  `engine-failed` sentence names no stderr file.

Docs added on `main` after v1.2.0, first released here:

- README, README.en and DEVELOPER: a bash version of the no-engine demo for Linux/macOS (`export PYTHONPATH`,
  `python3`), what the review-page URL does (random port, one-time `?t=` token swapped for a cookie, so curl sees a
  303), and how to stop a background `serve`. The "not tested outside Windows" line now says what did run:
  the no-engine demo and `verify/run_controls.py` (6/6) on Ubuntu 24.04 + Python 3.12.3, recorded in
  `verify/linux_cold_run.txt`. Transcription and `setup-runtime.ps1` remain Windows-only. The Linux run is of v1.2.0 and
  was not repeated for v1.3.0.

## v1.2.0 — 2026-12-10

Re-cut from the origin `local-transcript-maker` at commit `04d8513` (v1.1.1 and v1.1.2 were `bf469ec`). The origin
range `bf469ec..04d8513` has 22 commits; they change 10 shipped files and add 3 (`src/ltm/ui/gpu_state.py`,
`tests/test_gpu_state.py`, `tests/test_out_of_memory.py`), so `reference-impl/` now has 101 files (was 98). The rest
of the range is origin-only design and evaluation records that are not shipped (a Cohere Transcribe 2.0 measurement
round, a sherpa-onnx evaluation, prior-art notes, a speaker-diarization note, proposals); the five new origin
documents the shipped notes name are listed in `verify/unshipped_paths.txt`.

- New: engine failure code `out-of-memory`. A machine with no memory left for the speech model used to report as
  `crashed`, the same as the product being broken. The code is set only on a measurement: the exception is Python's
  `MemoryError`, or, measured right after the failure, the free memory where the model was going (GPU free memory
  from `nvidia-smi`, or the host's remaining commit on Windows) is smaller than the weights file. Anything unreadable
  stays `crashed`. The CLI says what to free and prints how much is free now; the review page has its own sentence;
  an agent gets the code with no prose (`reference-impl/src/ltm/AGENTS.md` error table).
- New: `python -m ltm.ui.gpu_state`, a read-only JSON reading of whether Windows has stopped the NVIDIA card
  (Device Manager code 43). When `decode` finds no usable GPU, the CLI now prints the exact restart command for a
  stopped card before offering the processor; it never runs the command. `determined: false` means the state could
  not be read.
- Changed: the review page shows a sentence for `out-of-memory` and `compute-unsupported` instead of the generic
  "the terminal has the engine's words"; a real-engine test failure now prints the host's state beside it.
- Docs in `reference-impl/`: the README names `skill/` and `tools/`; `CLAUDE.md` indexes the new origin records.
- Tests: the shipped suite is 539 passed, 5 skipped (v1.1.2: 520), acceptance controls 6/6, `verify/controls_run.txt`.
  The new code is covered by unit tests with injected readings; it was not run on a machine with low memory
  or a stopped card (`docs/EVIDENCE.md`). One local control run on 2026-12-10 reported 1 failure in K1 and did not
  name the test; later runs passed with 0 failed, so it is an unreproduced single failure. K1 now prints the failing
  test ids, so a recurrence names its test.
- Kit: `reference-impl/tests/test_gpu_state.py` carries invented hardware ids instead of the author's laptop's
  (declared edit E4, `docs/BUILD-SPEC.md` section 9); the parsed vendor and device ids are unchanged.
- Kit: `docs/EVIDENCE.md` now writes the `setup-runtime.ps1` line cites with the file name each time, so the cite
  checker resolves them.
- Not changed, still open at the origin: the `--json` refusal carries only `code` and `subject` (the failure detail
  is not in it), and the CLI's `engine-failed` sentence ("See the stderr file it names") still names no file. This range does
  not close either: the closed response schema (`agentapi/schema.py`) is untouched, `cli.py:77` is unchanged, and
  the new `out-of-memory` sentence prints a free-memory line, not a file path.

## v1.1.2 — 2026-12-06

Kit-only fix; `reference-impl/` is unchanged (still the origin `local-transcript-maker` at `bf469ec`; the
refresh check of origin `90d65d9` found 0 of 98 shipped files differing).

- Fix: `setup-runtime.ps1` pinned `faster-whisper==1.2.1` but not PyAV. faster-whisper 1.2.1 requires `av` with no
  upper bound and calls `av.open(..., metadata_errors="ignore")`; PyAV 19 (19.0.2 on PyPI by 2026-12-06) removed
  that argument, so a runtime built as documented failed every `decode` with
  `TypeError: open() got an unexpected keyword argument 'metadata_errors'`. The script now installs
  `av==17.0.0` in the same pip call and stops if the venv reports another PyAV. Reported from a real install;
  `setup-runtime.ps1 -Yes -SkipModel` was run in a fresh clone (Windows PowerShell 5.1, exit 0, PyAV 17.0.0).
- New `verify/check_runtime_av.py`: run it with the runtime's own interpreter to check an existing install
  (no network, writes nothing); `verify/av_pin_run.txt` records it failing on PyAV 19.0.2 and passing on 17.0.0.
- Existing installs: `reference-impl\runtime\asr-py\Scripts\python.exe -m pip install "av==17.0.0"`; the model
  is not downloaded again.

## v1.1.1 — 2026-12-04

Re-cut from the origin `local-transcript-maker` at commit `bf469ec` (the code changes are `31c1c91` and `bf469ec`).

- Fix: `decode` with VAD on (the default) failed as `engine-failed: vad-kept-impossible` on an AAC-in-MP4 file
  whose audio never pauses (speech or music to the end), which covers most phone videos. AAC decodes past the
  container's duration (the edit list trims codec priming that the engine keeps): measured on a 19.84 s MP4,
  ffprobe 19.842993 s, decoded 19.876 s (+33 ms); the same audio as WAV differed by 0.01 ms. The VAD check now
  bounds `vad_kept` by the engine's own decoded length (`info.duration`), at most `CODEC_DECODE_SLACK` = 0.3 s past
  the probed container, so an engine claiming 10 s of audio that is not there still fails, and so does a decoded
  length that is not a number (NaN falls back to the probe). The failure detail gains `ceiling`, and `decoded`
  when the engine reported one. Workaround on v1.1.0: `--no-vad`, or convert to WAV first.
- New tests `test_vad_kept_may_reach_the_engines_own_decoded_length` (fails on v1.1.0, passes here) and
  `test_vad_ceiling_ignores_a_decoded_length_that_is_not_a_number`.
- Not changed: the `--json` refusal still carries only `code` and `subject` (the failure detail is not in it).

## v1.1.0 — 2026-11-23

Re-cut from the origin `local-transcript-maker` at commit `e473403` (v1.0.0 was `0e3728c`).

- `glossary` no longer reports a lexicon term written in Simplified-only characters (验收 for 驗收) as a
  sound-alike. It is counted in the plan summary (`passed_over["script-variant"]`, also in the plan file and in
  `DetectResponse.passed_over`). One-directional: characters that are also Traditional (后, 系, 价) still flag.
  This fixes the v1.0.0 known limit "Simplified/Traditional mixing raises glossary false alarms".
- New opt-in detector `script-switch` (`ltm detect --script hant|hans`, default expectation `hant`, not in the
  default set): flags runs of cues in the other Chinese script and adds `script_cues` counts to the plan summary.
  Never converts text.
- New data `src/ltm/detect/data/simplified_variants.tsv`, derived from OpenCC (Apache-2.0) with its notice
  (`NOTICE-opencc.txt`), and its builder `tools/build_simplified_variants.py`.
- Demo run: `docs/assets/demo/desk/` gains r002 (same detect, same 15-term lexicon, new code): 15 glossary findings
  where r001 (v1.0.0 code) has 27; hero picture rebuilt from r002.
- `verify/run_controls.py` K6: the script rules on the demo run, two-sided (6 controls now).
- Not collected here (their records are not shipped): 12 test modules, one more than v1.0.0
  (`tests/test_script_switch.py`).

## v1.0.0 — 2026-11-22

First public release, cut from the origin `local-transcript-maker` at commit `0e3728c`.

- `ltm` (standard library only): `intake`, `decode`, `detect`, `plan`, `show`, `runs`, `accept`, `cite`,
  `open`, `cancel`; the local review page (`python -m ltm.ui.serve`); the agent namespace (`ltm agent
  guide | which | register`).
- New in this cut: the output root is resolved per machine (`--root` > `LTM_ROOT` > `<home>/TranscriptDesk`);
  `intake --from-url / --from-note` records where a file came from (`came_from` on the intake marker; the JSON
  response carries `came_from_count` only).
- `setup-runtime.ps1`: builds the speech runtime (faster-whisper 1.2.1, Systran/faster-whisper-large-v3 checked
  by SHA-256), asks before downloading.
- `verify/run_controls.py`: 5 acceptance controls (4 two-sided); `verify/recipe_mfp_to_ltm.py`: the optional
  media-fetch-read-kit recipe as a program.
- README pictures rebuilt by `docs/assets/build_assets.py` from a real run of the author's own narration.
- Known limits at release: Simplified/Traditional mixing raises glossary false alarms (fixed in v1.1.0); 11 test
  modules need unshipped measured recordings and are not collected here.

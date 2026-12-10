# EVIDENCE — what was measured, what enforces what, what is not claimed

## Measured for this release (v1.2.0, 2026-12-10: the suite and controls rows and the fresh-clone run are re-measured; the v1.1.2 rows (2026-12-06) and the rest from v1.1.1, 2026-12-04, Windows 11, Python 3.12.7, and the demo rows were measured for v1.1.0 on 2026-11-22/23 — the code they exercise did not change)

| What | Result | Record |
|---|---|---|
| v1.1.2 PyAV pin: `av.open(..., metadata_errors="ignore")` (faster-whisper 1.2.1's call) | PyAV 19.0.2: TypeError, exit 1; PyAV 17.0.0: decodes, exit 0; the author's runtime (17.0.0): exit 0 | `verify/av_pin_run.txt` |
| v1.1.2 `setup-runtime.ps1 -Yes -SkipModel` in a fresh clone, Windows PowerShell 5.1 | exit 0; pip installed faster-whisper 1.2.1 and av 17.0.0; the installed faster-whisper declares `av>=11` and its `audio.py` calls `av.open(input_file, mode="r", metadata_errors="ignore")`; `check_runtime_av.py` with that venv: PASS, exit 0. Weights not downloaded | `verify/av_pin_run.txt` |
| Acceptance controls | 6/6 pass | `verify/controls_run.txt` |
| Shipped test suite (in the controls' scratch copy) | 539 passed, 5 skipped, 0 failed; 12 modules not collected (records not shipped). 19 more passing tests than v1.1.2 (new `tests/test_out_of_memory.py` and `tests/test_gpu_state.py`, one added in `tests/test_cli.py`). One local `verify/run_controls.py` run on 2026-12-10 reported 1 failure in K1 and did not name the test (its output was not kept, and K1 now prints failing node ids); later runs of the same suite passed with 0 failed: two direct pytest runs under the controls' environment and one more `run_controls.py` run (none of these three outputs is stored in `verify/`), and the stored fresh-clone runs A and B in `verify/fresh_clone_run.txt`. It is recorded as an unreproduced single failure | `verify/controls_run.txt` K1 |
| Same suite at the origin (commit `bf469ec`), with every record present | 822 passed | origin run 2026-12-04 before the v1.1.1 cut (not re-runnable here; not repeated for `04d8513`) |
| v1.2.0 `out-of-memory` and the graphics-card reading: unit tests only | the classifier, the CLI sentence, the page sentence and the agent code are exercised with injected readings; no run here was on a machine with low memory or a stopped card (the code was written from one such incident at the origin, 2026-12-09) | `reference-impl/tests/test_out_of_memory.py`, `reference-impl/tests/test_gpu_state.py` |
| v1.1.1 VAD fix, measured on a 19.84 s synthetic MP4 (AAC; three colour cards, Windows TTS narration to the end) | ffprobe 19.842993 s; faster-whisper 1.2.1 decoded 318,021 samples = 19.876 s; VAD kept one span of all of it (+33.32 ms over the container); the same audio as WAV: 19.843 s, +0.01 ms. v1.1.0 failed `decode` twice with `vad-kept-impossible`; v1.1.1 decoded it with VAD on (4 cues) | origin run 2026-12-04, not shipped (test file and clip are the author's); the stub test `test_vad_kept_may_reach_the_engines_own_decoded_length` pins the numbers |
| Fresh clone under an empty home | see file | `verify/fresh_clone_run.txt` |
| Demo decode: the author's own narration, 17 min 16 s | 483 sentences, one language stretch (zh, agreement 1.000), 0 findings without a lexicon; about 104 s from intake to the first revision on the author's GPU, model load included (the record's `created_at` stamps 09:29:50 and 09:31:34; no separate decode timer is recorded) | `docs/assets/demo/desk/校讀/narration-6c80e41d/` |
| Same run, `detect` with 15 script terms (correct forms only), v1.0.0 code (revision r001, kept as the "before") | 27 glossary findings; true mishearings include 假單→价单, 假別→价别, 人事→人士, 選課→選客 (several), 重試→重视, 亞穩態→亚文太, 瑞士起司→瑞士启示; false alarms include correct words written in Simplified (验收, 学务处, 旧系统, 选课, 入口网站) | `_findings/r001.json`, `_plans/r001.json` there |
| Same `detect`, same lexicon, v1.1.0 code (revision r002, made 2026-11-23 local time, stamped 2026-11-22T18:36:42Z in `_origin.json`, with `ltm detect narration-6c80e41d --rev r000 --lexicon docs/assets/demo/lexicon-campus-systems.json`) | 15 glossary findings; `passed_over` `script-variant` 12; K6 shows 27 again with the rule switched off in the same code. The 12 passed over are exactly the false alarms of r001 (verified by a span comparison of r001 and r002, 12 removed, 0 added). Findings kept include 研究系统 (taken as a sound-alike of 旧系统), which may itself be a false alarm | `_findings/r002.json`, `_plans/r002.json` there; `verify/controls_run.txt` K6 |
| `script-switch` on the same recording (`detect --script hant` / `hans`, no lexicon) | cues by script hant 68, hans 363, none 52 (sum 483); 2 runs when Traditional is expected, 3 when Simplified is expected | `verify/controls_run.txt` K6 |
| mfp probe of the same video (public, the author's own) | one video item, sidecar `captions` zh-TW srt, `captionsUnconfirmed` false: the recipe would stop at step 2 for this post | run 2026-11-22, not shipped (the fixtures in `verify/fixtures/` copy its shape with invented ids) |

Numbers from the origin's own design records (cue counts of other recordings, decode variance, compute-type
costs) are cited by the shipped `reference-impl/README.md` and code comments; their records are listed in
`verify/unshipped_paths.txt` and are not re-measured here.

## Enforcement map

| Rule the docs state | Enforced by | Kind |
|---|---|---|
| No network module import in any shipped module outside `ltm/ui/` (the `ui` layer is exempt: `reference-impl/src/ltm/ui/serve.py:59` imports `http.server` for the loopback review page, `:78` host 127.0.0.1); that nothing leaves the machine is a design rule, not asserted by this test | `reference-impl/tests/test_layering.py:393` `test_no_network_imports` (module list at :82-86), per-file check :324; positive control :416 | code (test) for the non-`ui` layers only, K2 two-sided; `ui/` process only |
| Agent responses carry no free text (INV-12) | `reference-impl/src/ltm/agentapi/schema.py:197` `check_response`; `reference-impl/tests/test_agentapi_schema.py:27`, negative control :78 | code |
| The URL from `--from-url` stays out of `--json` | `reference-impl/src/ltm/agentapi/schema.py` (the response has only `came_from_count`); `reference-impl/tests/test_cli_came_from.py:30` | code, K4 two-sided |
| `--from-url` accepts only http(s) with a host, no whitespace or control characters, ≤ 2048 | `reference-impl/src/ltm/store/came_from.py:35` `_SHAPE`, :54 `clean_url` | code |
| A plain re-intake keeps earlier `came_from` rows | `reference-impl/src/ltm/store/came_from.py:100` `merged`; `reference-impl/tests/test_intake_came_from.py` | code |
| Output root `--root` > `LTM_ROOT` > home | `reference-impl/src/ltm/store/layout.py:32` `default_root`; `reference-impl/tests/test_root.py` | code, K5 |
| CLI and agent call one function | `reference-impl/tests/test_agentapi_schema.py:168`; `reference-impl/tests/test_two_faces.py:150` (the `agent` namespace imports no store, engine or detector; the other `ui` modules may, `reference-impl/tests/test_layering.py:44`) | code |
| The review page binds to 127.0.0.1 with a per-launch token | `reference-impl/src/ltm/ui/serve.py:78` `HOST`, :1385 `token_urlsafe(32)`; `reference-impl/tests/test_ui_serve.py:310` | code |
| A lexicon term in Simplified-only characters is passed over and counted, never a finding; characters that are also Traditional still flag | `reference-impl/src/ltm/detect/soundalike.py:129` `same_word`; `reference-impl/src/ltm/detect/detectors.py:838` (the `passed_over["script-variant"]` count); the pinning tests (`reference-impl/tests/test_glossary.py`) are not collected here | code; checked here by K6 on the demo run, two-sided (rule on 15 findings, off 27) |
| `script-switch` flags runs of the other Chinese script, counts cues by script and never converts text | `reference-impl/src/ltm/detect/detectors.py:466` `ScriptSwitch`; `reference-impl/src/ltm/detect/scriptform.py:63` `other_runs`; its tests (`reference-impl/tests/test_script_switch.py`) are not collected here | code; K6 prints runs for each expected script (2 vs 3) |
| The engine's weights are the expected files | `setup-runtime.ps1` SHA-256 table | code (at setup only) |
| The speech runtime gets PyAV 17.0.0, not a PyAV that faster-whisper 1.2.1 cannot call (v1.1.2) | `setup-runtime.ps1:52` pin, `setup-runtime.ps1:54` version read, `setup-runtime.ps1:55` version check; `verify/check_runtime_av.py` for an existing install | code (at setup only; run once with `-SkipModel` in a fresh clone, `verify/av_pin_run.txt`); the check is two-sided there |
| LLM correction runs only after the user says yes, each time | the calling agent (`reference-impl/src/ltm/AGENTS.md` §9a); ltm itself makes no LLM call | process only |
| Do not accept glossary replacements without the user | `AGENTS.md` adaptation rules | process only |
| Do not install media-fetch-read-kit unasked | `AGENTS.md`, `reference-impl/skill/SKILL.md` | process only |
| VAD may keep at most what the engine decoded, never more than 0.3 s past the probed file; a 10 s overclaim, or a decoded length that is not a number, still fails (v1.1.1) | `reference-impl/src/ltm/engine/runner.py:450` `CODEC_DECODE_SLACK`, `:453` `vad_ceiling`, `:488` the comparison; `reference-impl/tests/test_engine.py:769` (measured AAC case, fails on v1.1.0), `:814` (NaN and absent decoded length) | code, rung 0 (examples) |
| An engine failure caused by missing memory is its own code, `out-of-memory`, decided by the exception's type or by measured free memory against the weights file, never by reading the message; anything unreadable stays `crashed` (v1.2.0) | `reference-impl/src/ltm/engine/sidecar.py:251` `out_of_memory`, `:504` the call; `reference-impl/src/ltm/engine/contract.py:319` the code in the closed set; `reference-impl/tests/test_out_of_memory.py:45` (the classifier never reads the message) | code, rung 0 (examples); not run on a machine with low memory |
| A finding needs two independent signals (except a 5-fold repeat) | `reference-impl/src/ltm/detect/` (thresholds.py, candidates.py); calibration tests are among the modules not collected here | code; its calibration is not re-checked in this pack |

## Not claimed

- That a transcript is correct, or that every error is found: the detectors cover repeats, decoder anomalies and
  glossary sound-alikes only (`script-switch`, opt-in, reports where the script changed, not whether a word is wrong).
- That every Simplified spelling is passed over: only Simplified-only characters are, by design; a term using 后, 系
  or 价 (also Traditional characters) can still be flagged.
- Detector calibration on a public machine: the tests that hold it need the author's measured recordings.
- Any platform but Windows 11; any Python but 3.12.
- Bit-reproducible decodes (GPU float16 is not).
- That `setup-runtime.ps1`'s downloads stay available or unchanged upstream; a changed file fails its SHA-256.

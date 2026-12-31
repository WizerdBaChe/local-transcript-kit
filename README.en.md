<div align="center">

# local-transcript-kit

**Transcribe a recording on your own machine, and mark where the transcript was probably misheard.**

A machine transcript never raises its hand where it is wrong. `ltm` transcribes locally with faster-whisper, then looks for suspicious sentences with independent signals: a line repeated over and over, anomalies the decoder reports about itself, and words that sound like a term from your glossary but are written differently. It marks them and says why; whether to change anything is your call. Audio and text never leave your machine.

[繁體中文](README.md) · **English**

[![release](https://img.shields.io/github/v/release/WizerdBaChe/local-transcript-kit?style=flat-square)](https://github.com/WizerdBaChe/local-transcript-kit/releases/latest)
[![code: MIT](https://img.shields.io/badge/code-MIT-22863a?style=flat-square)](LICENSE)
[![docs: CC BY 4.0](https://img.shields.io/badge/docs-CC_BY_4.0-22863a?style=flat-square)](LICENSE-DOCS)
[![offline](https://img.shields.io/badge/audio-never_leaves_your_machine-1f2328?style=flat-square)](docs/EVIDENCE.md)
[![Python 3.12](https://img.shields.io/badge/python-3.12_tested-1f2328?style=flat-square)](docs/DEVELOPER.md#環境)
[![Windows 11](https://img.shields.io/badge/Windows_11-tested-1f2328?style=flat-square)](docs/DEVELOPER.md#環境)

[Example](#at-a-glance) · [Usage](#usage) · [From a post URL](#starting-from-a-post-url-optional) · [Limits](#limits) · [Developer guide (zh-TW)](docs/DEVELOPER.md) · [For agents](AGENTS.md) · [Changelog](CHANGELOG.md)

<img src="docs/assets/hero.png" alt="The ltm review page for a 17-minute narration. Left panel, the overall verdict: 0:00 to 17:16 is Chinese, the two independent signals agree at 1.000, 483 sentences. Right panel, headed 15 findings: each has a line with the time, sentence number and evidence codes, then the transcript sentence with the suspicious characters highlighted in yellow." width="960">

<sub>Built by <code>docs/assets/build_assets.py</code>, which starts this repo's <code>python -m ltm.ui.serve --read-only</code> and captures it in a browser. The recording is the author's own 17-minute narration (Traditional Chinese), decoded once on the author's machine, then checked against 15 terms taken from the script (correct forms only; the tool was not told what the mistakes look like). Real mishearings among these 15: 假單 heard as 价单, 假別 as 价别, 人事 as 人士, 選課 as 選客, 重試 as 重视, 亞穩態 as 亚文太, 瑞士起司 as 瑞士启示. The engine drifted into Simplified characters midway; v1.0.0 flagged the correctly heard words written in Simplified (验收, 学务处 and others, 12 places) as sound-alikes, v1.1.0 does not and only counts them under <code>passed_over</code> in the plan file (see <a href="#limits">Limits</a>). The 15 that remain can still contain false alarms (for example 研究系统 taken as a sound-alike of 舊系統); a flag means "take a look". The page UI is English; the transcript is Chinese.</sub>

</div>

## What it solves

- **A transcript does not tell you where it is wrong.** Fluent text hides a hallucinated sentence, a decoder loop pasted five times, a term heard as a sound-alike. `ltm` does not promise to correct it; it tells you **where to doubt and why**.
- **Two signals before it says "problem".** One signal is a note; two or more independent signals on the same span make a finding (one exception: the same cue repeated 5 or more times in a row is a finding on its own). Glossary sound-alikes are their own line: "please look", never an automatic replacement.
- **Nothing is overwritten.** Every decode and every accepted edit opens a new revision (r000, r001, ...); old ones stay, each recording whether a person or an agent made it.
- **People and agents use the same functions.** `--json` is the agent face of every verb (a test pins that both faces call one function); responses carry no free-text field.

## At a glance

```text
$ python -m ltm --root docs/assets/demo/desk plan narration-6c80e41d     (excerpt)
run narration-6c80e41d revision r002
  15 finding(s), 0 note(s), 0 proposed edit(s)
  [glossary] c50 chars 6-8  entry=1, kind=2, script=1, source=0
      1:48  三分钟内送出[价单]
```

The glossary that produced it: `docs/assets/demo/lexicon-campus-systems.json` (15 terms, correct forms only).

## Usage

### Hand it to your agent

```text
Read AGENTS.md at https://github.com/WizerdBaChe/local-transcript-kit/tree/v1.3.0 (pin v1.3.0, not main) and follow it:
1. run verify/run_controls.py and compare it with verify/controls_run.txt, then tell me;
2. tell me what the speech engine will download and where, and wait for my yes before setup-runtime.ps1;
3. then set up ltm and show me `ltm agent register --dry-run`.
Do not change any control's verdict; report any difference.
```

### See a result without the speech engine

Python 3.12 only; no network, no API key, no GPU. From the repo root:

```powershell
$env:PYTHONPATH = "reference-impl/src"
python -m ltm --root docs/assets/demo/desk plan narration-6c80e41d
python -m ltm.ui.serve --root docs/assets/demo/desk --read-only
```

Linux / macOS (bash; a stock Ubuntu has only `python3`):

```bash
export PYTHONPATH="reference-impl/src"
python3 -m ltm --root docs/assets/demo/desk plan narration-6c80e41d
python3 -m ltm.ui.serve --root docs/assets/demo/desk --read-only
```

The second command prints a URL on `127.0.0.1` with a different port each launch and a one-time `?t=` token; opening it swaps the token for a cookie and redirects to `/` (curl alone sees a 303). Ctrl-C ends it; if you started it in the background, use `kill`. This no-engine path and `verify/run_controls.py` ran on Ubuntu 24.04 + Python 3.12.3, 6/6 passing (recorded on v1.2.0, not repeated for v1.3.0): [`verify/linux_cold_run.txt`](verify/linux_cold_run.txt).

### Transcribe your own recording

```powershell
powershell -ExecutionPolicy Bypass -File setup-runtime.ps1   # states the download (~3.1 GB model + packages) and asks first
$env:PYTHONPATH = "reference-impl/src"
python -m ltm intake "talk.m4a"
python -m ltm decode <run>
python -m ltm detect <run> --lexicon my-terms.json        # optional
python -m ltm.ui.serve
```

Output goes to `$LTM_ROOT`, else `<home>/TranscriptDesk`. `ffprobe` must be on PATH. Without a GPU it asks before falling back to the CPU.

**With an NVIDIA card** you also need NVIDIA's cuBLAS library (the CUDA Toolkit 12 has it). It is not shipped here on purpose, because the right build depends on your card. You need not check first: without it, the first `decode` stops, names the missing file and prints the two commands that install it. To check ahead, run `python -m ltm.ui.gpu_state --steps`. This was tested with ctranslate2 4.7.1 and a new install may get a newer one: if you see `crashed` and the log says `cublas64_12.dll is not found`, run that same command, or add `--compute-type int8 --device cpu` to `decode` to use the processor.

### Starting from a post URL (optional)

`ltm` reads local files only. To start from a public post, **[media-fetch-read-kit](https://github.com/WizerdBaChe/media-fetch-read-kit) is recommended, not required**:

1. `mfp probe <url> --write-subs --json`: does the video carry the uploader's captions?
2. `captions`: that is the text; fetch it with `mfp fetch --write-subs`, no transcription needed. `auto-captions` are the platform's own recognition: ask the user which to use.
3. Neither: `mfp fetch <url> --json`, then `ltm intake <file> --from-url <url>`.

**Boundary:** each tool installs and works alone; neither reads the other's folders; you or your agent carry the path and the URL between them. mfp does no speech-to-text; ltm makes no network call except downloading the model at setup. Recipe as a program: [`verify/recipe_mfp_to_ltm.py`](verify/recipe_mfp_to_ltm.py).

## Flow

<img src="docs/assets/flow.en.png" alt="Flow diagram. Top row, grey dashed, optional: a post URL goes to media-fetch-read-kit, which checks for uploader captions; if present use them, no transcription; if not, save the video into the main path. Blue main path: 1 a local recording, 2 intake registers it and may record its source URL, 3 decode runs faster-whisper locally, 4 detect finds repeats, decoder alarms and glossary sound-alikes, 5 the review page lists which sentences and why, 6 you decide; accepting opens a new revision and the old one is kept." width="100%">

<sub>Drawn by <a href="docs/assets/build_assets.py"><code>docs/assets/build_assets.py</code></a>; each box maps to a passage listed in <a href="docs/DEVELOPER.md#readme-流程圖對照">the developer guide</a>.</sub>

<details><summary>Text version (mermaid)</summary>

```mermaid
flowchart LR
  U[Post URL optional] -.-> M{media-fetch-read-kit: uploader captions?}
  M -.->|yes| S[Use the captions]
  M -.->|no: save the video| R
  R[1 Local recording] --> I[2 intake]
  I --> D[3 decode locally]
  D --> T[4 detect]
  T --> P[5 review page]
  P --> Y[6 you decide: accept opens a new revision]
```

</details>

## What's new (v1.3.0)

- **Fix: on a machine without the CUDA Toolkit the first decode crashed and did not say what was missing** (reported by a user from a real install). It read as `crashed`, with `cublas64_12.dll is not found` only in the log; on a card with little memory it even read as `out-of-memory`, which sends you to close programs for nothing. It now has its own code, `gpu-library-missing`: it names the file and prints two PowerShell lines (install `nvidia-cublas-cu12` from PyPI, about 550 MB, then copy the files into the engine's folder). It prints them and never runs them. `python -m ltm.ui.gpu_state --steps` asks again at any time. The library is not bundled on purpose: the right build depends on your card.
- **New: a warning when the whole transcript may be a translation.** The engine sometimes writes a Chinese recording out in English. When the language heard and the language written disagree for more than half of the recording, the CLI and the review page say so in plain words; an agent reads `maybe_translated`. No warning is not a clean bill: only Chinese and English are compared.
- **Fix: some MP4/m4a files were refused after decoding.** When a file declares less than it holds (for example a video joined from downloaded segments), v1.2.0 decoded it, then failed and kept nothing. The decoded length now counts; a file that decodes to less than it declares is still refused.
- **Fix: with `TEMP` set to a short name (spelled like `LONGNA~1`), control K1 had 5 failures.** The product was right; the tests compared two spellings of one folder.
- Acceptance 6/6; the shipped suite has 571 passing tests (v1.2.0: 539). The cuBLAS failure was reproduced and fixed with the real engine on one RTX 50-series laptop card with CUDA taken off PATH; for the PyPI package only the file list was checked, it was not downloaded and installed.
- Still open (also open at the origin): the `--json` refusal carries only `code` and `subject`, and the CLI's `engine-failed` sentence still does not say where the stderr file is. Full list in [`CHANGELOG.md`](CHANGELOG.md).

### Carried from v1.2.0

- **New: measured low memory has its own failure code, `out-of-memory`.** A machine without room for the speech model used to report `crashed`, which reads like a broken product. The code is set only on a measurement (it says the measured free memory was below what the model needs, not that this was the confirmed cause): the exception is Python's `MemoryError`, or, right after the failure, the free memory where the model was going (GPU free memory, or the host's remaining commit) is smaller than the weights file. Anything unreadable stays `crashed`. The CLI says what to free and how much is free now, the review page has its own sentence, an agent gets the code and no prose.
- **New: `python -m ltm.ui.gpu_state`**, a read-only reading of whether Windows has stopped the NVIDIA card (Device Manager code 43). When `decode` finds no usable GPU, the CLI first prints the restart command for a stopped card, then offers the processor; it prints the command and never runs it.
- Acceptance unchanged at 6/6; the shipped suite has 539 passing tests (v1.1.2: 520). The new code is covered by unit tests with injected readings only; it has not been run on a machine with low memory or a stopped card. One local acceptance run on 2026-12-10 reported 1 failure in K1 and did not name the test; later runs had 0 failed, so it is recorded as an unreproduced single failure, and K1 now prints failing test ids.

### Carried from v1.1.2

- **Fix: a speech runtime built as documented failed at decode.** `setup-runtime.ps1` pinned faster-whisper 1.2.1 but not PyAV, which faster-whisper requires without an upper bound, so a new install got the latest PyAV. PyAV 19 removed an argument faster-whisper passes when it opens a file, and `decode` failed when opening the file with `TypeError: open() got an unexpected keyword argument 'metadata_errors'` (reported by a user from a real install; reproduced here in a venv holding PyAV 19.0.2). The script now pins PyAV 17.0.0 (the version the author decodes with) and checks it after installing. The product code is unchanged. Already installed: run `reference-impl\runtime\asr-py\Scripts\python.exe -m pip install "av==17.0.0"` (that interpreter, not the system `python`, or the fix lands in the wrong place), then `verify\check_runtime_av.py` with the same interpreter should print PASS; the model does not need downloading again.

### Carried from v1.1.1

- **Fix: phone videos failed to transcribe.** An MP4 (AAC audio) whose sound never pauses (speech or music to the end) made v1.1.0 fail with `engine-failed: vad-kept-impossible` under the default settings. AAC decodes slightly past the length the file states (33 ms on a measured 19.84 s clip), and the check read that as "VAD kept more audio than exists". The ceiling is now the engine's own decoded length, at most 0.3 s past the file; an absurd number (10 s too long) still fails. Workaround on v1.1.0: `--no-vad`, or convert to WAV first.
- Acceptance unchanged at 6/6; the shipped suite now has 520 passing tests (the two added pin this fix), [`verify/controls_run.txt`](verify/controls_run.txt).

### Carried from v1.1.0

- **No more false alarms for Simplified spellings:** when the engine writes a glossary term in Simplified characters (验收 for 驗收), `glossary` no longer reports a sound-alike; it counts it in `passed_over["script-variant"]`. The rule is one-directional: only Simplified-only characters count as the same word; characters that are also Traditional (后, 系, 价) still flag, by design, because they may be a different word. The demo run gains r002: the same glossary gives 15 findings (r001 from v1.0.0 has 27; the 12 removed are all Simplified spellings).
- **New detector `script-switch`:** `detect --script hant|hans` (expects Traditional by default, not in the default detector set) flags runs of the other Chinese script and counts cues per script; it never converts text. The character table comes from OpenCC (Apache-2.0), see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
- New acceptance control K6 (the script rules on the demo recording, two-sided): 6/6 pass, [`verify/controls_run.txt`](verify/controls_run.txt).
- v1.0.0 contents: `ltm` (standard library only), its tests, the agent contract, `setup-runtime.ps1`.
- Output root no longer hard-coded: `--root` > `LTM_ROOT` > `<home>/TranscriptDesk`.
- `intake --from-url / --from-note` records where a file came from (`came_from` in `_intake/<run>.json`); the JSON response carries only a count.
- The media-fetch-read-kit recipe as a runnable program, tested on two invented mfp outputs.

## You want... read...

| You want | Read |
|---|---|
| What is enforced by code vs by process | [`docs/EVIDENCE.md`](docs/EVIDENCE.md) "Enforcement map" |
| The recorded acceptance run | [`verify/controls_run.txt`](verify/controls_run.txt) |
| To adapt it | [`docs/DEVELOPER.md`](docs/DEVELOPER.md) (zh-TW), [`docs/BUILD-SPEC.md`](docs/BUILD-SPEC.md) |
| An agent install | [`AGENTS.md`](AGENTS.md) |
| A read-only agent route | [`llms.txt`](llms.txt) |
| The calling contract | [`reference-impl/src/ltm/AGENTS.md`](reference-impl/src/ltm/AGENTS.md), [`reference-impl/skill/SKILL.md`](reference-impl/skill/SKILL.md) |
| Third-party licences | [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) |

## Limits

- **It does not promise correct words.** It recognises repeats, decoder self-reported anomalies and sound-alikes of terms you give it; any other mistake is invisible to it. The hero narration had 0 findings without a glossary and still contains errors.
- **Script matching is one-directional:** a glossary term written in Simplified-only characters is passed over and counted; characters that are also Traditional (后, 系, 价) still flag, a deliberate trade-off. `script-switch` only tells you where the script changed; it neither converts nor judges.
- **Two decodes of one file differ** (GPU float16 is not bit-reproducible); do not re-run to "confirm".
- **Less test coverage than the origin:** the detector calibration tests need the author's measured real recordings (other people's speech, not publishable); 12 modules are not collected here and are named in the run.
- **Transcription is tested on Windows 11 + Python 3.12 only** (the no-engine demo and controls also ran on Ubuntu 24.04). The engine needs a ~3.1 GB model; a GPU is optional (CPU is several times slower); an NVIDIA card also needs the cuBLAS library, see "Usage".
- **Catches careless changes, not an adversary.** The review page binds to 127.0.0.1 with a per-launch token; it is a single-user tool. See [`docs/EVIDENCE.md`](docs/EVIDENCE.md).
- **LLM correction is off by default** and not part of this acceptance; it sends suspicious sentences off the machine, so it asks every time.

## Author

巴哲 BaChe · [GitHub](https://github.com/WizerdBaChe) · [Website](https://wizerdbache.com/) · [YouTube](https://www.youtube.com/@wizerdbache) · [Threads](https://www.threads.com/@wizerd.bache)

## Licence

Code [MIT](LICENSE); documentation, images and the demo run record [CC BY 4.0](LICENSE-DOCS); third-party material in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

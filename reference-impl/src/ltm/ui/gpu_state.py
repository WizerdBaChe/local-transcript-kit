"""Is the graphics card stopped by Windows? A read-only answer for the no-GPU pause.

`compute-unsupported` says THIS machine cannot do the asked arithmetic right now.
It does not say why, and on the user's hybrid-graphics laptop there are two very
different whys (2026-12-09):

* the card is asleep or simply absent -- nothing a person can do, the processor
  is the answer;
* Windows has STOPPED the card (Device Manager problem code 43,
  `CM_PROB_FAILED_POST_START`), which a restart of the device clears in seconds.

The second looked exactly like the first: ctranslate2 saw 0 CUDA devices, the
footage card skipped its transcript, and a selftest crashed on the missing cues.
The card had been stopped since the morning. This module tells the two apart by
asking Windows for the display devices' state; it never restarts anything (that
needs an administrator, and it is the person's call), it prints the command.

Every uncertainty answers `None` ("not determined"): not Windows, PowerShell
missing, a timeout, output that does not parse. Only a reading that names an
NVIDIA display device with a problem code is a finding.

A third why arrived with the public kit (I-31, reported 2026-12-15): the card runs,
but NVIDIA's cuBLAS file is not installed. The kit does not ship it on purpose -- the
right build follows the card, and the author expects a bundled one to break more
machines than it fixes -- so this names the missing file and prints the step that installs it. It
installs nothing.

`python -m ltm.ui.gpu_state --steps` prints the same advice in words for a person.

`python -m ltm.ui.gpu_state` prints the reading as JSON for an agent; the agent
response contract (INV-12) is untouched, this is a separate read.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from typing import Callable, Optional, Sequence

from ..engine import contract, runner

NVIDIA = "VEN_10DE"
# Device Manager problem codes worth a sentence of their own; any other non-zero
# code is still reported, with its number.
NAMED = {43: "Windows stopped it after it reported a problem (code 43)",
         22: "it is disabled in Device Manager (code 22)",
         31: "its driver did not load (code 31)"}
QUERY = ("Get-PnpDevice -Class Display -ErrorAction Stop | "
         "Select-Object FriendlyName,Status,Problem,InstanceId | ConvertTo-Json -Compress")
TIMEOUT_S = 15
LIBRARIES_TIMEOUT_S = 60                # it imports the engine, slow on a cold disk


def _query_windows() -> Optional[str]:
    """The raw JSON PowerShell prints for the display devices, or None."""
    if sys.platform != "win32":
        return None
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", QUERY],
                           capture_output=True, timeout=TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace")


def stopped_cards(query: Optional[Callable[[], Optional[str]]] = None) -> Optional[list[dict]]:
    """NVIDIA display devices Windows reports with a problem; [] when all are fine.

    None means the state could not be read, which is not the same as "fine".
    `_query_windows` is looked up at call time, so a test can replace it.
    """
    raw = (query or _query_windows)()
    if not raw or not raw.strip():
        return None
    try:
        rows = json.loads(raw)
    except ValueError:
        return None
    if isinstance(rows, dict):          # PowerShell prints one device as an object
        rows = [rows]
    if not isinstance(rows, list):
        return None
    out = []
    for r in rows:
        if not isinstance(r, dict):
            return None
        iid = str(r.get("InstanceId") or "")
        if NVIDIA not in iid.upper():
            continue
        try:
            problem = int(r.get("Problem") or 0)
        except (TypeError, ValueError):
            return None
        if problem or str(r.get("Status") or "").upper() not in ("OK", ""):
            out.append({"name": str(r.get("FriendlyName") or "NVIDIA graphics card"),
                        "status": str(r.get("Status") or ""), "problem": problem,
                        "instance_id": iid})
    return out


def restart_command(card: dict) -> str:
    return f'pnputil /restart-device "{card["instance_id"]}"'


def advice(cards: Optional[list[dict]]) -> list[str]:
    """Sentences for a person; empty when there is nothing they can fix."""
    if not cards:
        return []
    lines = []
    for c in cards:
        why = NAMED.get(c["problem"], f"Windows reports a problem with it (code {c['problem']})")
        lines += [f"the graphics card is not running: {c['name']} -- {why}.",
                  "restarting it usually brings it back. In an administrator PowerShell run:",
                  f"  {restart_command(c)}",
                  "or restart Windows, then run this again."]
    return lines


def gpu_libraries() -> Optional[dict]:
    """What the speech interpreter says about its cuBLAS file, or None.

    `{"missing": [names], "engine_dir": ..., "packages_dir": ...}`. Asked of THAT
    interpreter, because it is the one that has ctranslate2 (R8/R9).
    """
    try:
        r = subprocess.run([contract.sidecar_python(), str(runner.sidecar_script()),
                            "--gpu-libraries"],
                           stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=LIBRARIES_TIMEOUT_S)
        reading = json.loads(r.stdout.decode("ascii", "replace")) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return reading if isinstance(reading, dict) and reading.get("missing") is not None else None


def install_steps(reading: Optional[dict], python: Optional[str] = None) -> list[str]:
    """The PowerShell lines that put the missing file where ctranslate2 loads it from.

    The copy is needed: ctranslate2 preloads every .dll in its OWN folder and does not
    look inside the `nvidia` packages. Only the cuBLAS files go there, for the same
    reason: one file in that folder that cannot load stops the engine from starting.
    Empty when nothing is missing or nothing was read.
    """
    if not reading or not reading["missing"]:
        return []

    def quoted(text: str) -> str:
        # PowerShell ends a quoted string at a typographic quote as well
        return "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", text) + "'"
    major = re.sub(r"\D", "", reading["missing"][0].split("_")[-1])
    source = reading["packages_dir"] + r"\nvidia\cublas\bin"
    return [f"& {quoted(python or contract.sidecar_python())} -m pip install nvidia-cublas-cu{major}",
            f"Get-ChildItem -LiteralPath {quoted(source)} -Filter cublas*.dll | "
            f"Copy-Item -Destination {quoted(reading['engine_dir'])}"]


def library_advice(reading: Optional[dict]) -> list[str]:
    """Sentences for a person after a `gpu-library-missing` failure."""
    if reading is None:
        return ["which file it is could not be read just now. "
                "`python -m ltm.ui.gpu_state --steps` asks again and prints the install step."]
    steps = install_steps(reading)
    if not steps:
        return ["the library loads now, so there is nothing to install: run it again."]
    return [f"missing: {', '.join(reading['missing'])}",
            "to install it (several hundred MB from PyPI), run these in PowerShell:",
            *(f"  {s}" for s in steps),
            "or install NVIDIA's CUDA Toolkit of the same major version, then run this again."]


def free_memory_mb() -> Optional[tuple[int, int]]:
    """(available, total) physical memory in MB on Windows; None elsewhere or on failure."""
    if sys.platform != "win32":
        return None
    import ctypes                                       # noqa: PLC0415

    class _Status(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    s = _Status()
    s.dwLength = ctypes.sizeof(_Status)
    try:
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
            return None
    except (AttributeError, OSError):
        return None
    return s.ullAvailPhys // 2**20, s.ullTotalPhys // 2**20


def host_note(cards: Optional[list[dict]] = None, memory: Optional[tuple[int, int]] = None,
              read: bool = True) -> str:
    """One line on the host's state, for a failure message whose cause may be the machine (I-21).

    A real-engine test that dies because the HOST cannot load a model (no memory, a stopped
    card) used to read exactly like the product being broken. This line does not change any
    verdict; it puts the host's state beside the failure so the reader looks there first.
    """
    if read:
        cards = stopped_cards() if cards is None else cards
        memory = free_memory_mb() if memory is None else memory
    parts = []
    if cards is None:
        parts.append("graphics card state not determined")
    elif cards:
        parts += [f"graphics card STOPPED: {c['name']} (code {c['problem']}); "
                  f"restart as administrator: {restart_command(c)}" for c in cards]
    else:
        parts.append("graphics card running")
    parts.append(f"free memory {memory[0]:,} of {memory[1]:,} MB" if memory else "free memory not determined")
    return "; ".join(parts)


def main(argv: Sequence[str] = ()) -> int:
    cards = stopped_cards()
    libraries = gpu_libraries()
    if "--steps" in argv:
        for sentence in [*advice(cards), *library_advice(libraries)]:
            print(sentence)
        return 0
    print(json.dumps({"determined": cards is not None, "stopped": cards or [],
                      "restart": [restart_command(c) for c in cards or []],
                      "libraries": {"determined": libraries is not None,
                                    "missing": libraries["missing"] if libraries else [],
                                    "install": install_steps(libraries)}}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

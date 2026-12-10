"""`gpu_state`: a stopped graphics card is told apart from an absent one.

The positive input is the shape Windows printed on 2026-12-09 while the RTX 5070
was in code 43 (`Get-PnpDevice` gave Status Error, Problem
CM_PROB_FAILED_POST_START = 43); the negative is the same machine's reading after
the user restarted the card (both devices OK, Problem 0), captured verbatim.
Both run through the same parser; the asserted value is the list of stopped
cards, recorded on both sides.
"""
import json

from ltm.ui import gpu_state

NV_ID = "PCI\\VEN_10DE&DEV_2D58&SUBSYS_3D481043&REV_A1\\E5EEE16B412DB04800"
AMD_ID = "PCI\\VEN_1002&DEV_164E&SUBSYS_3D481043&REV_D8\\4&16012499&0&0041"
# verbatim from this machine after the restart (2026-12-09)
REAL_OK = ('[{"FriendlyName":"NVIDIA GeForce RTX 5070 Laptop GPU","Status":"OK","Problem":0,'
           '"InstanceId":"PCI\\\\VEN_10DE\\u0026DEV_2D58\\u0026SUBSYS_3D481043\\u0026REV_A1\\\\E5EEE16B412DB04800"},'
           '{"FriendlyName":"AMD Radeon(TM) 610M","Status":"OK","Problem":0,'
           '"InstanceId":"PCI\\\\VEN_1002\\u0026DEV_164E\\u0026SUBSYS_3D481043\\u0026REV_D8\\\\4\\u002616012499\\u00260\\u00260041"}]')


def _stopped(problem=43):
    rows = json.loads(REAL_OK)
    rows[0]["Status"], rows[0]["Problem"] = "Error", problem
    return json.dumps(rows)


def test_code_43_is_found_and_the_healthy_machine_is_not():
    bad = gpu_state.stopped_cards(lambda: _stopped())
    good = gpu_state.stopped_cards(lambda: REAL_OK)
    assert bad == [{"name": "NVIDIA GeForce RTX 5070 Laptop GPU", "status": "Error",
                    "problem": 43, "instance_id": NV_ID}]
    assert good == []
    assert gpu_state.advice(good) == []


def test_the_advice_names_the_cause_and_the_exact_restart_command():
    lines = gpu_state.advice(gpu_state.stopped_cards(lambda: _stopped()))
    text = "\n".join(lines)
    assert "code 43" in text and "administrator" in text
    assert f'pnputil /restart-device "{NV_ID}"' in text
    # an unnamed code still gets its number, never silence
    assert "code 10" in "\n".join(gpu_state.advice(gpu_state.stopped_cards(lambda: _stopped(10))))


def test_only_the_nvidia_card_counts():
    rows = json.loads(REAL_OK)
    rows[1]["Status"], rows[1]["Problem"] = "Error", 43
    assert gpu_state.stopped_cards(lambda: json.dumps(rows)) == []
    assert AMD_ID == rows[1]["InstanceId"]


def test_one_device_printed_as_an_object_is_read():
    one = json.dumps(json.loads(_stopped())[0])
    assert [c["problem"] for c in gpu_state.stopped_cards(lambda: one)] == [43]


def test_anything_unreadable_is_not_determined_rather_than_fine():
    for raw in (None, "", "not json", "42", '[{"InstanceId": "%s", "Problem": "x"}]' % "VEN_10DE"):
        assert gpu_state.stopped_cards(lambda raw=raw: raw) is None, raw
    assert gpu_state.advice(None) == []


def test_the_host_note_puts_the_machine_state_beside_a_failure():
    """I-21: the note a real-engine failure carries. Asserted value: the card clause, both sides."""
    stopped = gpu_state.host_note(gpu_state.stopped_cards(lambda: _stopped()), (1279, 31965), read=False)
    healthy = gpu_state.host_note([], (20000, 31965), read=False)
    unknown = gpu_state.host_note(None, None, read=False)
    assert "STOPPED" in stopped and f'pnputil /restart-device "{NV_ID}"' in stopped
    assert "free memory 1,279 of 31,965 MB" in stopped
    assert "running" in healthy and "STOPPED" not in healthy
    assert unknown == "graphics card state not determined; free memory not determined"


def test_free_memory_is_read_on_this_machine_or_said_unknown():
    m = gpu_state.free_memory_mb()
    import sys
    if sys.platform == "win32":
        assert m is not None and 0 < m[0] <= m[1]
    else:
        assert m is None


# the human-face pair (stopped card -> restart line; healthy card -> nothing) lives in
# test_cli.py beside `_no_gpu_cli`, which it uses

"""Check that a speech-runtime interpreter can open audio the way faster-whisper 1.2.1 does.

Run it WITH the runtime's own interpreter (no network, writes nothing):

    reference-impl\\runtime\\asr-py\\Scripts\\python.exe verify\\check_runtime_av.py

faster-whisper 1.2.1 (faster_whisper/audio.py decode_audio) calls
av.open(file, mode="r", metadata_errors="ignore"). PyAV 19 removed that argument, so on PyAV >= 19 every
`ltm decode` fails with TypeError. setup-runtime.ps1 pins av==17.0.0 since v1.1.2.

Prints the PyAV version and the result; exit 0 = the call works, 1 = it fails (with the fix), 2 = PyAV missing.
"""
import io
import struct
import sys
import wave


def tiny_wav() -> io.BytesIO:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(struct.pack("<1600h", *([0] * 1600)))  # 0.1 s of silence
    buf.seek(0)
    return buf


def main() -> int:
    try:
        import av
    except ImportError:
        print("PyAV not importable with this interpreter: run this with the runtime's python.exe")
        return 2
    version = av.__version__
    try:
        with av.open(tiny_wav(), mode="r", metadata_errors="ignore") as container:
            frames = sum(1 for _ in container.decode(audio=0))
    except TypeError as exc:
        print(f"FAIL  PyAV {version}: {exc}")
        print('fix:  run  python -m pip install "av==17.0.0"  with this same interpreter')
        return 1
    print(f"PASS  PyAV {version}: av.open(metadata_errors=...) works, {frames} audio frame(s) decoded")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Separação de voz e instrumental com Demucs (htdemucs)."""

from __future__ import annotations

import functools
import subprocess
import sys
from pathlib import Path

from cantae.prep.ai import torch_device

MODEL = "htdemucs"


@functools.cache
def _model():
    from demucs.pretrained import get_model

    model = get_model(MODEL)
    model.to(torch_device()).eval()
    return model


def separate(wav: Path, outdir: Path) -> tuple[Path, Path]:
    """Retorna (instrumental, voz)."""
    cmd = [
        sys.executable, "-m", "demucs",
        "--two-stems", "vocals",
        "-n", MODEL,
        "-d", torch_device(),
        "-o", str(outdir),
        str(wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"Falha na separação de voz: {proc.stderr.strip()[-500:]}")
    base = outdir / MODEL / wav.stem
    inst, voc = base / "no_vocals.wav", base / "vocals.wav"
    if not (inst.is_file() and voc.is_file()):
        raise RuntimeError("Demucs não gerou as faixas esperadas.")
    return inst, voc

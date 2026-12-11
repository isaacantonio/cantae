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


def isolate_vocals(src: Path, dst: Path) -> Path:
    """Isola a voz de um trecho curto, em memória (usado na verificação de palavras, cenário A)."""
    import soundfile as sf
    import torch
    import torchaudio
    from demucs.apply import apply_model

    model = _model()
    audio, sr = sf.read(str(src), dtype="float32", always_2d=True)
    wav = torch.from_numpy(audio.T.copy())
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)
    if sr != model.samplerate:
        wav = torchaudio.functional.resample(wav, sr, model.samplerate)
    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        sources = apply_model(model, ((wav - mean) / std)[None].to(torch_device()), progress=False)[0]
    vocals = (sources[model.sources.index("vocals")] * std + mean).mean(0)
    sf.write(str(dst), vocals.cpu().numpy(), model.samplerate)
    return dst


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

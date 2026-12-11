"""Melodia de referência a partir da voz isolada (torchcrepe)."""

from __future__ import annotations

from pathlib import Path

from cantae.library import Melody
from cantae.prep.ai import torch_device

HOP_S = 0.01
SAMPLE_RATE = 16000
PERIODICITY_MIN = 0.5


def extract_melody(vocals: Path) -> Melody:
    import numpy as np
    import soundfile as sf
    import torch
    import torchaudio
    import torchcrepe

    audio, sr = sf.read(str(vocals), dtype="float32", always_2d=True)
    mono = torch.from_numpy(audio.mean(axis=1)).unsqueeze(0)
    if sr != SAMPLE_RATE:
        mono = torchaudio.functional.resample(mono, sr, SAMPLE_RATE)
    device = torch_device()
    pitch, periodicity = torchcrepe.predict(
        mono,
        SAMPLE_RATE,
        hop_length=int(SAMPLE_RATE * HOP_S),
        fmin=60.0,
        fmax=1000.0,
        model="tiny",
        batch_size=2048,
        device=device,
        return_periodicity=True,
    )
    periodicity = torchcrepe.filter.median(periodicity, 3)
    pitch = torchcrepe.filter.mean(pitch, 3)
    hz = pitch.squeeze(0).cpu().numpy()
    hz[periodicity.squeeze(0).cpu().numpy() < PERIODICITY_MIN] = 0.0
    return Melody(hop_s=HOP_S, hz=[float(x) for x in np.round(hz, 1)])

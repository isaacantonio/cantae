"""Utilitários comuns da IA local: dispositivo (GPU/CPU) e carregamento das DLLs CUDA."""

from __future__ import annotations

import functools
import os
import sys
from pathlib import Path

if sys.platform == "darwin":
    # No Mac, o PyTorch e o CTranslate2 trazem cada um a sua cópia do OpenMP; sem isto, a segunda derruba o programa.
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")


@functools.cache
def torch_device() -> str:
    import torch

    from cantae.prep.download import ensure_ffmpeg_on_path

    ensure_ffmpeg_on_path()
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

    if torch.cuda.is_available():
        # No Windows, o CTranslate2 (faster-whisper) usa as DLLs CUDA/cuDNN distribuídas com o PyTorch.
        lib = Path(torch.__file__).parent / "lib"
        if hasattr(os, "add_dll_directory") and lib.is_dir():
            os.add_dll_directory(str(lib))
            os.environ["PATH"] = f"{lib}{os.pathsep}{os.environ.get('PATH', '')}"
        return "cuda"
    return "cpu"


def whisper_model_name() -> str:
    return os.environ.get("CANTAE_WHISPER_MODEL", "small")

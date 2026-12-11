"""Aplicação FastAPI do Cantaê!."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from cantae.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.ensure_dirs()

    app = FastAPI(title="Cantaê!")
    app.state.settings = settings

    @app.get("/api/config")
    def config() -> dict:
        return settings.scoring()

    app.mount("/library", StaticFiles(directory=settings.library_dir), name="library")
    app.mount("/", StaticFiles(directory=settings.web_dir, html=True), name="web")
    return app

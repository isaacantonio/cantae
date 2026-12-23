"""Aplicação FastAPI do Cantaê!."""

from __future__ import annotations

import os
import re
import shutil
import threading
import uuid
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from cantae.library import VOCALS_FILE, list_songs, load_song, save_song, song_dir
from cantae.prep.jobs import JobQueue
from cantae.prep.timing import shift_lines
from cantae.ranking import PlayerBook, archive_results, compute_ranking, read_results
from cantae.remote import PORT as REMOTE_PORT
from cantae.remote import RemoteHub, is_local, lan_ip, phone_may_access, qr_svg
from cantae.results import append_result
from cantae.short import short_version
from cantae.settings import Settings, get_settings


class SourceIn(BaseModel):
    source: str


class LyricsIn(BaseModel):
    artist: str | None = None
    title: str
    text: str


class SyncIn(BaseModel):
    syncOffsetMs: int


class TimingIn(BaseModel):
    starts: list[float]


def refine_lines(lines, vocals, melody):
    from cantae.prep.onsets import refine_from_files

    return refine_from_files(lines, vocals, melody)


class ShortIn(BaseModel):
    endLine: int | None = None


class VerifyIn(BaseModel):
    songId: str
    scenario: str
    lineCount: int | None = None  # versão curta: só as primeiras linhas contam


def _real_jobs(settings: Settings) -> JobQueue:
    from cantae.prep.steps import RealSteps

    return JobQueue(settings.library_dir, settings.temp_dir / "prep", RealSteps())


def _real_verifier(settings: Settings):
    from cantae.verify import VerifySessions

    def transcribe(path, language):
        from cantae.prep.lyrics_ai import transcribe_text

        return transcribe_text(path, language)[1]

    def isolate(src, dst):
        from cantae.prep.separate import isolate_vocals

        return isolate_vocals(src, dst)

    def warm_up():
        try:
            from cantae.prep.lyrics_ai import _faster_whisper
            from cantae.prep.separate import _model

            _faster_whisper()
            _model()
            print("Cantaê!: modelos de verificação carregados.")
        except Exception as exc:  # sem extra "ai" instalado, a verificação fica indisponível
            print(f"Cantaê!: modelos de IA indisponíveis ({exc}).")

    threading.Thread(target=warm_up, daemon=True).start()
    return VerifySessions(settings.temp_dir, transcribe, isolate=isolate, bonus_points=settings.scoring()["wordsBonusPoints"])


class CommandIn(BaseModel):
    token: str
    type: str
    singer: str | None = None
    songId: str | None = None
    practice: bool = False
    short: bool = False


def create_app(settings: Settings | None = None, jobs=None, verifier=None, lan: bool | None = None) -> FastAPI:
    settings = settings or get_settings()
    lan = os.environ.get("CANTAE_LAN") == "1" if lan is None else lan
    settings.ensure_dirs()
    jobs = jobs or _real_jobs(settings)
    verifier = verifier or _real_verifier(settings)
    if hasattr(verifier, "active"):
        jobs.busy = verifier.active

    app = FastAPI(title="Cantaê!")
    app.state.settings = settings
    players = PlayerBook(settings.players_file)
    hub = RemoteHub(settings.data_dir / "remote-token.txt")

    def _local_only(request: Request) -> None:
        if not is_local(request.client.host if request.client else None):
            raise HTTPException(403, "Só no computador do Cantaê!")

    def _song_or_404(song_id: str):
        if not re.fullmatch(r"[a-z0-9-]+", song_id) or not (song_dir(settings.library_dir, song_id) / "song.json").is_file():
            raise HTTPException(404, "Música não encontrada")
        return load_song(settings.library_dir, song_id)

    @app.get("/api/config")
    def config() -> dict:
        return settings.scoring()

    # ---------- biblioteca ----------
    @app.get("/api/songs")
    def songs() -> list[dict]:
        return list_songs(settings.library_dir)

    @app.get("/api/songs/{song_id}")
    def song(song_id: str) -> dict:
        s = _song_or_404(song_id)
        return {**s.model_dump(by_alias=True), "short": short_version(s.lines, s.short_end_line)}

    @app.put("/api/songs/{song_id}/short")
    def set_short(song_id: str, body: ShortIn) -> dict:
        """Escolhe à mão a última linha da versão curta (null volta para a escolha automática)."""
        s = _song_or_404(song_id)
        if body.endLine is not None and not (0 <= body.endLine < len(s.lines)):
            raise HTTPException(400, "Linha inválida.")
        s.short_end_line = body.endLine
        save_song(s, settings.library_dir)
        return {"short": short_version(s.lines, s.short_end_line)}

    @app.patch("/api/songs/{song_id}")
    def patch_song(song_id: str, body: SyncIn) -> dict:
        s = _song_or_404(song_id)
        s.sync_offset_ms = body.syncOffsetMs
        save_song(s, settings.library_dir)
        return {"ok": True}

    @app.delete("/api/songs/{song_id}")
    def delete_song(song_id: str) -> dict:
        _song_or_404(song_id)
        shutil.rmtree(song_dir(settings.library_dir, song_id))
        return {"ok": True}

    @app.post("/api/songs/{song_id}/reprocess")
    def reprocess_song(song_id: str) -> dict:
        _song_or_404(song_id)
        return jobs.reprocess(song_id).to_dict()

    @app.put("/api/songs/{song_id}/timing")
    def set_timing(song_id: str, body: TimingIn) -> dict:
        s = _song_or_404(song_id)
        try:
            s.lines = shift_lines(s.lines, body.starts)
        except ValueError as e:
            raise HTTPException(400, str(e))
        save_song(s, settings.library_dir)
        return {"ok": True}

    @app.post("/api/songs/{song_id}/timing/auto")
    def auto_timing(song_id: str, apply: bool = False) -> dict:
        """Sugere (ou aplica) o acerto do início das linhas pela voz isolada."""
        s = _song_or_404(song_id)
        try:
            new_lines, _n = refine_lines(s.lines, song_dir(settings.library_dir, song_id) / VOCALS_FILE, s.melody)
        except ImportError:
            raise HTTPException(503, "Os modelos de IA não estão instalados.")
        changes = [
            {"index": i, "text": a.text, "before": a.start, "after": b.start}
            for i, (a, b) in enumerate(zip(s.lines, new_lines))
            if a.start != b.start
        ]
        if apply and changes:
            s.lines = new_lines
            save_song(s, settings.library_dir)
        return {"changes": changes, "applied": apply and bool(changes)}

    # ---------- preparação ----------
    @app.get("/api/prep/jobs")
    def list_jobs() -> list[dict]:
        return [j.to_dict() for j in jobs.list()]

    @app.post("/api/prep/jobs")
    def submit(body: SourceIn) -> dict:
        if not body.source.strip():
            raise HTTPException(400, "Informe um link ou arquivo.")
        return jobs.submit(body.source).to_dict()

    @app.post("/api/prep/upload")
    async def upload(file: UploadFile) -> dict:
        name = re.sub(r"[^\w.\- ]", "_", file.filename or "audio")
        folder = settings.temp_dir / "uploads" / uuid.uuid4().hex[:8]
        folder.mkdir(parents=True)
        dest = folder / name
        with dest.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        return jobs.submit(str(dest)).to_dict()

    @app.post("/api/prep/jobs/{job_id}/lyrics")
    def confirm(job_id: str, body: LyricsIn) -> dict:
        try:
            return jobs.confirm_lyrics(job_id, body.artist, body.title, body.text).to_dict()
        except KeyError:
            raise HTTPException(404, "Job não encontrado")
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.delete("/api/prep/jobs/{job_id}")
    def discard_job(job_id: str) -> dict:
        try:
            jobs.discard(job_id)
        except KeyError:
            raise HTTPException(404, "Job não encontrado")
        except ValueError as e:
            raise HTTPException(409, str(e))
        return {"ok": True}

    @app.get("/api/system/disk")
    def disk() -> dict:
        free = shutil.disk_usage(settings.data_dir).free
        return {"freeGb": round(free / 1024**3, 1)}

    # ---------- verificação e resultados ----------
    @app.post("/api/verify")
    def verify_start(body: VerifyIn) -> dict:
        s = _song_or_404(body.songId)
        if body.lineCount is not None and 0 < body.lineCount < len(s.lines):
            s = s.model_copy(update={"lines": s.lines[: body.lineCount]})
        return {"sessionId": verifier.start(s, "A" if body.scenario == "A" else "B")}

    @app.post("/api/verify/{sid}/lines/{index}")
    async def verify_line(sid: str, index: int, request: Request) -> dict:
        accepted = verifier.add_line(sid, index, await request.body())
        return {"accepted": accepted}

    @app.post("/api/verify/{sid}/finish")
    def verify_finish(sid: str) -> dict:
        try:
            return verifier.finish(sid)
        except KeyError:
            raise HTTPException(404, "Sessão não encontrada")

    @app.post("/api/results")
    def results(record: dict) -> dict:
        name = str(record.get("name") or "").strip()
        if not name:
            raise HTTPException(400, "Informe o nome do jogador.")
        player = players.upsert(name)
        row = append_result(settings.results_file, {**record, "name": player["name"], "playerId": player["id"]})
        ranking = compute_ranking(read_results(settings.results_file))["players"]
        pos = next((i + 1 for i, p in enumerate(ranking) if p["id"] == player["id"]), None)
        total = next((p["total"] for p in ranking if p["id"] == player["id"]), 0)
        return {"row": row, "player": {**player, "total": total, "position": pos}}

    # ---------- jogadores e ranking ----------
    @app.get("/api/players")
    def list_players() -> list[dict]:
        return players.list()

    @app.get("/api/ranking")
    def ranking() -> dict:
        return compute_ranking(read_results(settings.results_file))

    @app.post("/api/ranking/clear")
    def clear_ranking() -> dict:
        return {"archived": archive_results(settings.results_file, settings.archive_dir)}

    # ---------- celular (controle remoto) ----------
    @app.post("/api/remote/pair")
    def remote_pair(request: Request) -> dict:
        _local_only(request)
        if not lan:
            return {"lan": False}
        return _pairing(hub.pair())

    def _pairing(token: str) -> dict:
        url = f"http://{lan_ip()}:{REMOTE_PORT}/remote.html#t={token}"
        return {"lan": True, "token": token, "url": url, "qrSvg": qr_svg(url)}

    @app.get("/api/remote/info")
    def remote_info(request: Request) -> dict:
        """Estado do celular. Se já há um pareado, devolve o mesmo QR (abrir a caixa de novo não troca o celular)."""
        _local_only(request)
        if lan and hub.token:
            return {**_pairing(hub.token), "paired": True}
        return {"lan": lan, "paired": False}

    @app.post("/api/remote/command")
    def remote_command(body: CommandIn) -> dict:
        cmd = {k: v for k, v in body.model_dump().items() if k != "token"}
        if cmd["type"] != "start":
            cmd = {"type": cmd["type"]}
        try:
            hub.push(body.token, cmd)
        except PermissionError:
            raise HTTPException(403, "Este celular não controla mais o Cantaê!")
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"ok": True}

    @app.get("/api/remote/commands")
    def remote_commands(request: Request) -> list[dict]:
        _local_only(request)
        return hub.take()

    @app.post("/api/remote/status")
    def remote_set_status(request: Request, status: dict) -> dict:
        _local_only(request)
        hub.set_status(status)
        return {"ok": True}

    @app.get("/api/remote/status")
    def remote_status(request: Request, token: str = "") -> dict:
        if not is_local(request.client.host if request.client else None) and not hub.valid(token):
            raise HTTPException(403, "Este celular não controla mais o Cantaê!")
        return hub.status()

    @app.middleware("http")
    async def same_site_only(request: Request, call_next):
        # Um site qualquer aberto no Chrome não pode mandar o Cantaê! apagar músicas ou o ranking.
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin:
            if urlsplit(origin).netloc != request.headers.get("host", ""):
                return JSONResponse({"detail": "Pedido de outro site recusado."}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def phone_guard(request: Request, call_next):
        # Aparelhos da rede só enxergam a página do celular e o que ela usa.
        if not is_local(request.client.host if request.client else None):
            path = request.url.path
            if path in ("/", "/index.html"):
                return RedirectResponse("/remote.html")
            if not phone_may_access(path):
                return JSONResponse({"detail": "Só no computador do Cantaê!"}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def revalidate_web_files(request: Request, call_next):
        # A página é atualizada com frequência: o navegador sempre confere (ETag/304)
        # em vez de reaproveitar JS/CSS antigos misturados com HTML novo.
        response = await call_next(request)
        if not request.url.path.startswith(("/api/", "/library/")):
            response.headers["Cache-Control"] = "no-cache"
        return response

    app.mount("/library", StaticFiles(directory=settings.library_dir), name="library")
    app.mount("/", StaticFiles(directory=settings.web_dir, html=True), name="web")
    return app

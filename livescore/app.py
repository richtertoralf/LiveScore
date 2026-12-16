import asyncio
from contextlib import asynccontextmanager, suppress, ExitStack
import logging
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field, PrivateAttr, ValidationError

from . import __version__, build
from .config import ROOT
from .csv_import import CsvInvalid, template as csv_template
from . import xlsx_import
from .catalog import Catalog, CreateEvent, SelectEvent, ImportPreview, ImportEvent, ReplaceEvent, ResetEvent, ProfileCommand, SaveProfile
from .models import Count, ID, MatchResult, Model, SportProfile
from .profiles import display_profile
from .service import Conflict, running_match
from .storage import FileLease
from .auth import Auth, AuthConfig, COOKIE
from .auth_web import install_auth, same_origin
from .auth_reload import auth_reload_handler


class EventContext(Model):
    event_id: ID | None = None
    selection_token: UUID | None = None


class Command(EventContext):
    request_id: UUID
    expected_revision: Count


class MatchCommand(Command):
    match_id: ID


class Prepare(MatchCommand):
    participant_1: ID
    participant_2: ID
    side_l: ID
    side_r: ID


class Score(EventContext):
    request_id: UUID
    match_id: ID
    control_revision: Count
    participant_id: ID
    side: Literal["L", "R"]
    delta: int = Field(strict=True)


class Sets(Score):
    delta: int = Field(strict=True, ge=-1, le=1)


class ConfigCommand(Command):
    data: dict


class Counter(EventContext):
    request_id: UUID
    match_id: ID
    control_revision: Count
    participant_id: ID
    counter_id: ID
    period: int = Field(strict=True, ge=1)
    delta: int = Field(strict=True, ge=-1, le=1)


class Period(MatchCommand):
    period: int = Field(strict=True, ge=1)


class Intermission(MatchCommand):
    intermission: bool = Field(strict=True)


class CsvPreview(EventContext):
    content: str = Field(max_length=2 * 1024 * 1024)


class CsvImport(Command):
    content: str = Field(max_length=2 * 1024 * 1024)
    preview_token: str = Field(pattern=r'^[0-9a-f]{64}$')


# Arbeitsmappe als Base64 ohne data:-Präfix; höchstens 2 MiB Datei.
XLSX_CONTENT = 4 * -(-xlsx_import.MAX_BYTES // 3)


class XlsxPreview(EventContext):
    content: str = Field(max_length=XLSX_CONTENT)


class XlsxImport(Command):
    content: str = Field(max_length=XLSX_CONTENT)
    preview_token: str = Field(pattern=r'^[0-9a-f]{64}$')
    # Vor dem Lock außerhalb des Event-Loops gelesene Mappe (#69); nicht Teil der Anfrage und ihrer Signatur.
    _parsed: tuple | None = PrivateAttr(None)


class Finish(MatchCommand):
    result: MatchResult | None = None


class ResultCommand(MatchCommand):
    result: MatchResult | None


def create_app(data_file: Path | None = None, *, data_dir: Path | None = None, auth_config: AuthConfig | None = None):
    if data_dir is None:
        if data_file is None:
            raise ValueError("Datenverzeichnis fehlt.")
        data_dir = data_file.resolve().parent
    data_dir = data_dir.resolve()
    legacy = data_file.resolve() if data_file else data_dir / "tournament.json"
    auth_config = auth_config or AuthConfig(file=ROOT / 'config/auth.yml')

    @asynccontextmanager
    async def lifespan(app):
        with ExitStack() as cleanup:
            # One owner for the entire catalogue; also exclude a legacy single-event writer.
            for path in (data_dir / "active-event.json", legacy):
                lease = FileLease(path)
                lease.acquire()
                cleanup.callback(lease.release)
            app.state.service = Catalog(data_dir, legacy)
            app.state.auth = Auth(auth_config)
            async with auth_reload_handler(app.state.auth):
                yield

    app = FastAPI(title="LiveScore", version=__version__, lifespan=lifespan)
    # Der laufende Stand ist der, den der Prozess beim Start gelesen hat.
    running = build()
    install_auth(app, ROOT)

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(request, exc):
        # Never echo submitted passwords or tokens in validation responses.
        return JSONResponse({"detail": "invalid_input"}, status_code=422)

    @app.exception_handler(Conflict)
    async def conflict_handler(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(CsvInvalid)
    async def csv_handler(request, exc):
        return JSONResponse({"detail": str(exc), "errors": exc.errors}, status_code=422)

    @app.exception_handler(ValidationError)
    async def validation_handler(request, exc):
        return JSONResponse({"detail": "; ".join(e["msg"] for e in exc.errors())}, status_code=422)

    @app.exception_handler(ValueError)
    async def value_handler(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.exception_handler(OSError)
    async def storage_handler(request, exc):
        logging.exception("Persistenz fehlgeschlagen")
        return JSONResponse({"detail": "Speichern fehlgeschlagen. Aktion wurde nicht übernommen."}, status_code=503)

    @app.middleware("http")
    async def no_cache(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    @app.get("/api/v1/live")
    async def live():
        return app.state.service.live()

    @app.get("/api/v1/schedule")
    async def schedule():
        return app.state.service.schedule()

    @app.get("/api/version")
    async def version():
        return running

    @app.get("/api/v1/tournament")
    async def tournament():
        return app.state.service.view()

    @app.get("/api/v1/event-catalog")
    async def catalog():
        return app.state.service.listing()

    @app.get('/api/v1/sport-profiles')
    async def sport_profiles():
        service = app.state.service
        return dict(service.profiles.view(), event_profiles=[
            dict(id=event_id, event_name=state.event.name, profile=display_profile(state.event.sport_profile))
            for event_id, state in service.states.items() if state.event and state.event.sport_profile])

    @app.post('/api/v1/sport-profiles/save')
    async def save_profile(command: SaveProfile):
        return await app.state.service.profile_apply('save', command)

    @app.post('/api/v1/sport-profiles/delete')
    async def delete_profile(command: ProfileCommand):
        return await app.state.service.profile_apply('delete', command)

    @app.get("/api/v1/event-catalog/active")
    async def active_event():
        return app.state.service.selection

    def operator(request):
        return app.state.auth.config.enabled and request.state.session.username != 'admin'

    def library_profile(submitted):
        """Bediener übernehmen Profile der Bibliothek unverändert; die Pflege der Profile bleibt beim Admin (#64)."""
        if submitted is None:
            return True
        shown = display_profile(SportProfile.model_validate(submitted))
        return any(shown == display_profile(entry.profile) for entry in app.state.service.profiles.profiles)

    @app.post("/api/v1/event-catalog/create")
    async def create_event(request: Request, command: CreateEvent):
        if operator(request) and not library_profile(command.event.sport_profile):
            return JSONResponse({'detail': 'forbidden'}, status_code=403)
        return await app.state.service.catalog_apply("create", command)

    @app.post("/api/v1/event-catalog/select")
    async def select_event(command: SelectEvent):
        return await app.state.service.catalog_apply("select", command)

    @app.post("/api/v1/event-catalog/import/preview")
    async def preview_import(command: ImportPreview):
        return app.state.service.preview(command)

    @app.post("/api/v1/event-catalog/import")
    async def import_event(command: ImportEvent):
        return await app.state.service.catalog_apply("import", command)

    @app.post("/api/v1/event-catalog/replace")
    async def replace_event(command: ReplaceEvent):
        return await app.state.service.catalog_apply("replace", command)

    @app.post("/api/v1/event-catalog/reset")
    async def reset_event(command: ResetEvent):
        return await app.state.service.catalog_apply("reset", command)

    @app.get("/api/v1/event-catalog/{event_id}/export")
    async def export_event(event_id: ID):
        state = app.state.service.states.get(event_id)
        if state is None:
            return JSONResponse({"detail": "Veranstaltung nicht gefunden."}, status_code=404)
        return Response(state.model_dump_json(indent=2) + "\n", media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{event_id}.json"'})

    @app.get("/api/v1/matches")
    async def matches():
        return app.state.service.state.matches

    @app.get("/api/v1/events")
    async def events():
        return [e.model_dump(mode="json", exclude={"signature"}) for e in app.state.service.state.events]

    @app.post("/api/v1/config/{kind}")
    async def configure(request: Request, kind: Literal["event", "sport-profile", "play-areas", "participants", "referees", "matches"], command: ConfigCommand):
        # Bediener übernehmen nur unveränderte Bibliotheksprofile; eigene Profiländerungen bleiben dem Admin.
        if kind == 'sport-profile' and operator(request):
            submitted = command.data.get('sport_profile')
            if not library_profile(submitted):
                return JSONResponse({'detail': 'forbidden'}, status_code=403)
            # Nicht mitten im Kampf, und kein Feld wird dadurch öffentlicher als bisher (#61).
            state = app.state.service.state
            if running_match(state):
                return JSONResponse({'detail': 'Konfiguration ist während eines vorbereiteten oder laufenden Spiels gesperrt.'},
                                    status_code=409)
            old = state.event.sport_profile if state.event else None
            private = {field.id for field in old.fields if not field.public} if old else set()
            if submitted is not None:
                for field in submitted.get('fields') or []:
                    if field.get('id') in private:
                        field['public'] = False
        # Operators can edit event details, but cannot smuggle profile changes through that API.
        if (kind == 'event' and operator(request) and 'sport_profile' in command.data):
            submitted = command.data['sport_profile']
            profile = SportProfile.model_validate(submitted) if submitted is not None else None
            old = app.state.service.state.event
            if profile != (old.sport_profile if old else None):
                return JSONResponse({'detail': 'forbidden'}, status_code=403)
        return await app.state.service.apply("config/" + kind, command)

    @app.get("/api/v1/csv/{kind}")
    async def csv_download(kind: Literal["event", "participants", "matches"]):
        service = app.state.service
        if service.selection.active_event_id is None:
            return JSONResponse({"detail": "Keine Veranstaltung ausgewählt."}, status_code=409)
        name = f'{service.selection.active_event_id}-{kind}.csv'
        return Response(csv_template(service.state, kind), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/v1/csv/{kind}/preview")
    async def csv_preview(kind: Literal["event", "participants", "matches"], command: CsvPreview):
        return app.state.service.csv_preview(kind, command)

    @app.post("/api/v1/csv/{kind}")
    async def csv_import(kind: Literal["event", "participants", "matches"], command: CsvImport):
        return await app.state.service.apply("csv/" + kind, command)

    @app.get("/api/v1/xlsx")
    async def xlsx_download(language: Literal["de", "en", "cs"] = "de", blank: bool = False):
        service = app.state.service
        if service.selection.active_event_id is None:
            return JSONResponse({"detail": "Keine Veranstaltung ausgewählt."}, status_code=409)
        name = f'{service.selection.active_event_id}{"-blank" if blank else ""}.xlsx'
        return Response(xlsx_import.workbook(service.state, language, blank), media_type=xlsx_import.MEDIA_TYPE,
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/v1/xlsx/preview")
    async def xlsx_preview(command: XlsxPreview):
        # Lesen außerhalb des Event-Loops: Bedienung und Live-Ausgabe antworten weiter (#69).
        parsed = await asyncio.to_thread(xlsx_import.parse, command.content)
        return app.state.service.xlsx_preview(command, parsed)

    @app.post("/api/v1/xlsx")
    async def xlsx_upload(command: XlsxImport):
        command._parsed = await asyncio.to_thread(xlsx_import.parse, command.content)
        data = await app.state.service.apply("xlsx", command)
        # Wie in der Vorschau; hängt nur von der Datei ab und gilt daher auch für eine wiederholte request_id.
        return dict(data, ignored_sheets=command._parsed[2])

    @app.post("/api/v1/config/matches/remove")
    async def remove_match(command: MatchCommand):
        return await app.state.service.apply("remove-match", command)

    @app.post("/api/v1/live/prepare")
    async def prepare(command: Prepare):
        return await app.state.service.apply("prepare", command)

    @app.post("/api/v1/live/score")
    async def score(command: Score):
        if command.delta == 0:
            return JSONResponse({"detail": "invalid_input"}, status_code=422)
        return await app.state.service.apply("score", command)

    @app.post("/api/v1/live/sets")
    async def sets(command: Sets):
        if command.delta == 0:
            return JSONResponse({"detail": "invalid_input"}, status_code=422)
        return await app.state.service.apply("sets", command)

    def add_action(operation):
        async def action(command: MatchCommand):
            return await app.state.service.apply(operation, command)
        app.add_api_route("/api/v1/live/" + operation, action, methods=["POST"], name=operation)

    @app.post("/api/v1/live/counter")
    async def counter(command: Counter):
        if command.delta == 0:
            return JSONResponse({"detail": "delta muss -1 oder 1 sein."}, status_code=422)
        return await app.state.service.apply("counter", command)

    @app.post("/api/v1/live/period")
    async def period(command: Period):
        return await app.state.service.apply("period", command)

    @app.post("/api/v1/live/intermission")
    async def intermission(command: Intermission):
        return await app.state.service.apply("intermission", command)

    @app.post("/api/v1/live/finish")
    async def finish(command: Finish):
        return await app.state.service.apply("finish", command)

    @app.post("/api/v1/live/result")
    async def result(command: ResultCommand):
        return await app.state.service.apply("result", command)

    for operation in ("select", "unprepare", "start", "start-planned", "switch-sides", "undo", "reopen", "reset"):
        add_action(operation)

    @app.websocket("/api/v1/ws")
    async def websocket(ws: WebSocket):
        auth = app.state.auth
        sid = ws.cookies.get(COOKIE)
        session = auth.session(sid) if auth.config.enabled else None
        if auth.config.enabled and (not session or auth.restricted(session) or not same_origin(ws)):
            await ws.close(code=4401)
            return
        await ws.accept()
        service = app.state.service
        queue = service.subscribe()

        async def send():
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=5)
                except TimeoutError:
                    data = {"heartbeat": True}
                if auth.config.enabled and auth.session(sid) is not session:
                    await ws.close(code=4401)
                    return
                await asyncio.wait_for(ws.send_json(data), timeout=5)

        async def receive():
            while True:
                await ws.receive_text()

        tasks = [asyncio.create_task(send()), asyncio.create_task(receive())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (WebSocketDisconnect, TimeoutError, OSError, RuntimeError, asyncio.CancelledError):
            pass
        finally:
            service.subscribers.discard(queue)
            for task in tasks:
                task.cancel()
            with suppress(asyncio.CancelledError):
                await asyncio.gather(*tasks, return_exceptions=True)
            with suppress(RuntimeError, OSError, WebSocketDisconnect, asyncio.CancelledError):
                await ws.close()

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(ROOT / "static/index.html")

    @app.get("/config", include_in_schema=False)
    async def config_page():
        return FileResponse(ROOT / "static/config.html")

    @app.get("/events", include_in_schema=False)
    async def events_page():
        return FileResponse(ROOT / "static/events.html")

    @app.get("/briefing", include_in_schema=False)
    async def briefing_page():
        return FileResponse(ROOT / "static/briefing.html")

    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    return app

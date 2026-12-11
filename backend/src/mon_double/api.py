"""Local synthetic-only questionnaire API. No profile storage and no AI calls."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from mon_double.contracts import QUESTIONNAIRE, PortraitResponse, Profile
from mon_double.demo_data import load_snapshot
from mon_double.portrait import create_portrait


class BodyLimitMiddleware:
    def __init__(self, app, limit=4096):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > self.limit:
                await JSONResponse(
                    {"detail": "La requête est trop volumineuse."},
                    status_code=413,
                    headers={"Cache-Control": "no-store"},
                )(scope, receive, send)
                return
            if not message.get("more_body", False):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        async def uncached(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), (b"cache-control", b"no-store")]
            await send(message)

        await self.app(scope, replay, uncached)


def create_app() -> FastAPI:
    snapshot = load_snapshot()
    app = FastAPI(title="Mon Double", version="0.2.0")
    app.add_middleware(BodyLimitMiddleware)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request, _error):
        return JSONResponse(
            {"detail": "Vérifiez les réponses et leur compatibilité."}, status_code=422
        )

    @app.get("/v1/questionnaire")
    def questionnaire():
        return QUESTIONNAIRE

    @app.get("/v1/dataset")
    def dataset():
        return {
            "release_id": snapshot["release_id"],
            "data_kind": "synthetic",
            "reference_year": None,
            "methodology_version": "synthetic-guards-v1",
            "description": "Échantillon fictif construit pour tester le parcours et les calculs.",
            "real_data_enabled": False,
        }

    @app.post("/v1/portrait", response_model=PortraitResponse, response_model_exclude_none=True)
    def portrait(profile: Profile):
        return create_portrait(profile, snapshot)

    @app.get("/health/live")
    @app.get("/health/ready")
    def health():
        return {"status": "ok", "data_kind": "synthetic"}

    frontend = Path(__file__).resolve().parents[3] / "frontend/dist"
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app()

"""Synthetic default API with an explicit, guarded local real-data preview."""

import os
from contextlib import asynccontextmanager
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from mon_double.contracts import QUESTIONNAIRE, PortraitResponse, Profile
from mon_double.demo_data import load_snapshot
from mon_double.local_release import LocalRelease, verified_manifest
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


class LocalOnlyMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        allowed = {"localhost", "127.0.0.1", "::1"}
        try:
            host = urlsplit("//" + headers.get(b"host", b"").decode("latin-1")).hostname
            origin = headers.get(b"origin")
            parsed = urlsplit(origin.decode("latin-1")) if origin else None
            valid_origin = parsed is None or (
                parsed.hostname in allowed and parsed.scheme in {"http", "https"}
            )
        except ValueError:
            host, valid_origin = None, False
        try:
            local_client = ip_address(scope["client"][0]).is_loopback
        except (ValueError, TypeError, KeyError):
            local_client = False
        if not local_client or host not in allowed or not valid_origin:
            await JSONResponse(
                {"detail": "Cet aperçu INSEE est réservé à un accès local."},
                status_code=403,
                headers={"Cache-Control": "no-store"},
            )(scope, receive, send)
            return
        await self.app(scope, receive, send)


def create_app(
    *, local_release: Path | None = None, repository_root: Path | None = None
) -> FastAPI:
    root = repository_root or Path(__file__).resolve().parents[3]
    release = LocalRelease(local_release, root) if local_release is not None else None
    snapshot = None if release else load_snapshot()

    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            if release:
                release.close()

    app = FastAPI(title="Mon Double", version="0.3.0", lifespan=lifespan)
    app.state.local_release = release
    app.add_middleware(BodyLimitMiddleware)
    if release:
        app.add_middleware(LocalOnlyMiddleware)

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
        if release:
            return release.metadata()
        return {
            "release_id": snapshot["release_id"],
            "data_kind": "synthetic",
            "reference_year": None,
            "methodology_version": "synthetic-guards-v1",
            "description": "Échantillon fictif construit pour tester le parcours et les calculs.",
            "real_data_enabled": False,
            "public_release_allowed": False,
        }

    @app.post("/v1/portrait", response_model=PortraitResponse, response_model_exclude_none=True)
    def portrait(profile: Profile):
        if release:
            return release.portrait(profile)
        return create_portrait(profile, snapshot)

    @app.get("/health/live")
    @app.get("/health/ready")
    def health():
        return {"status": "ok", "data_kind": "insee" if release else "synthetic"}

    frontend = Path(__file__).resolve().parents[3] / "frontend/dist"
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


_local_path = os.environ.get("MON_DOUBLE_LOCAL_RELEASE")
_root = Path(__file__).resolve().parents[3]
_manifest = (
    verified_manifest(_root)
    if _local_path == "verified"
    else Path(_local_path)
    if _local_path
    else None
)
app = create_app(local_release=_manifest)

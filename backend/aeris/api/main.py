"""FastAPI application factory. Run:  uvicorn aeris.api.main:app"""
from __future__ import annotations
import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import db
from ..config import get_settings
from ..logging_setup import setup_logging
from . import routes_bayes, routes_dataset, routes_docs, routes_experiments, routes_results, routes_system

log = logging.getLogger("aeris.api")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        self.status, self.code, self.message, self.details = status, code, message, details


def create_app() -> FastAPI:
    st = get_settings()
    setup_logging(st.log_level)
    db.init_db()
    app = FastAPI(title="AERIS API", version="1.0.0", docs_url="/api/swagger", redoc_url=None, openapi_url="/api/openapi.json",
                  description="Offline civilian multimodal perception research workstation.")

    @app.exception_handler(ApiError)
    async def _api_err(_: Request, e: ApiError):
        return JSONResponse(status_code=e.status, content={"error": {"code": e.code, "message": e.message, "details": e.details}})

    @app.exception_handler(HTTPException)
    async def _http_err(_: Request, e: HTTPException):
        return JSONResponse(status_code=e.status_code, content={"error": {"code": f"http_{e.status_code}", "message": str(e.detail), "details": None}})

    @app.exception_handler(RequestValidationError)
    async def _val_err(_: Request, e: RequestValidationError):
        det = [{"loc": [str(x) for x in d["loc"]], "msg": d["msg"]} for d in e.errors()]
        return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Request validation failed", "details": det}})

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, e: Exception):
        rid = uuid.uuid4().hex[:8]
        log.exception("unhandled error", extra={"ctx": {"request_id": rid}})
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": f"Unexpected server error (ref {rid})", "details": None}})

    @app.middleware("http")
    async def _timing(request: Request, call_next):
        t = time.perf_counter()
        resp = await call_next(request)
        if request.url.path.startswith("/api"):
            log.info("request", extra={"ctx": {"method": request.method, "path": request.url.path, "status": resp.status_code, "ms": round((time.perf_counter() - t) * 1000, 1)}})
        return resp

    for r in (routes_system, routes_dataset, routes_bayes, routes_experiments, routes_results, routes_docs):
        app.include_router(r.router, prefix="/api")

    routes_experiments.recover_stale()

    dist = st.frontend_dist
    if dist.is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "Unknown API route")
            f = dist / path
            return FileResponse(f if path and f.is_file() else dist / "index.html")
    return app


app = create_app()

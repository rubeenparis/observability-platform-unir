import logging
import time

from fastapi import FastAPI, Query, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.telemetry import get_meter, get_tracer, instrument_app, setup_telemetry

setup_telemetry()

app = FastAPI(
    title="fastapi-demo",
    description="App mínima para probar trazas, métricas y logs con OpenTelemetry.",
    version="0.1.0",
)

tracer = get_tracer()
meter = get_meter()
logger = logging.getLogger("app")

request_counter = meter.create_counter(
    name="demo.http.requests",
    description="Número de peticiones HTTP recibidas",
    unit="1",
)
error_counter = meter.create_counter(
    name="demo.http.errors",
    description="Número de respuestas HTTP de error",
    unit="1",
)
request_duration = meter.create_histogram(
    name="demo.http.request.duration",
    description="Duración de las peticiones HTTP",
    unit="s",
)


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration = time.perf_counter() - start
            route = request.scope.get("route")
            route_path = getattr(route, "path", request.url.path)
            attrs = {
                "http.method": request.method,
                "http.route": route_path,
                "http.status_code": status_code,
            }
            request_counter.add(1, attrs)
            request_duration.record(duration, attrs)
            if status_code >= 500:
                error_counter.add(1, attrs)


app.add_middleware(MetricsMiddleware)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, StarletteHTTPException):
        return await http_exception_handler(request, exc)
    if isinstance(exc, RequestValidationError):
        return await request_validation_exception_handler(request, exc)

    span = trace.get_current_span()
    span.record_exception(exc)
    span.set_status(Status(StatusCode.ERROR, str(exc)))
    logger.exception("Unhandled application error path=%s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": str(exc)})


@app.get("/health")
def health():
    logger.info("Health check")
    return {"status": "ok"}


@app.get("/work")
def work(delay_ms: int = 200):
    with tracer.start_as_current_span("simulate.work") as span:
        span.set_attribute("work.delay_ms", delay_ms)
        time.sleep(delay_ms / 1000.0)
    logger.info("Work completed delay_ms=%s", delay_ms)
    return {"status": "done", "delay_ms": delay_ms}


@app.get("/error")
def error():
    logger.error("Forcing a simulated application error")
    raise RuntimeError("simulated failure")


@app.get("/users/{user_id}")
def get_user(user_id: int):
    with tracer.start_as_current_span("db.query") as span:
        span.set_attribute("db.system", "simulated")
        span.set_attribute("db.operation", "SELECT")
        span.set_attribute("user.id", user_id)
        time.sleep(0.05)
        if user_id <= 0:
            span.set_status(Status(StatusCode.ERROR, "invalid user id"))
            logger.warning("User lookup rejected user_id=%s", user_id)
            return JSONResponse(status_code=400, content={"detail": "user_id must be positive"})

    logger.info("User lookup completed user_id=%s", user_id)
    return {"id": user_id, "name": f"user-{user_id}"}


instrument_app(app)

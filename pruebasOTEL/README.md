# Plataforma de observabilidad (OTEL + FastAPI + Jaeger + Prometheus)

Demo mínima para entender **trazas**, **métricas** y **logs** con OpenTelemetry. Grafana no forma parte de esta fase.

## 1. Arquitectura

```
Cliente HTTP
    -> FastAPI (instrumentada con OpenTelemetry)
        -> OTEL Collector (OTLP)
            -> Jaeger (trazas)
            -> Prometheus (métricas, scrape del exporter)
            -> stdout del collector (logs OTLP)
```

La aplicación no habla con Jaeger ni Prometheus: exporta todo por **OTLP** al collector.

## 2. Requisitos

- Docker y Docker Compose

## 3. Arranque

```bash
docker compose up --build -d
```

O mediante el Makefile

```bash
make up
```

### 3.1. UIs:

| Servicio | URL |
|---|---|
| App FastAPI | http://localhost:8000 |
| Docs OpenAPI | http://localhost:8000/docs |
| Jaeger | http://localhost:16686 |
| Prometheus | http://localhost:9090 |
| Métricas scrape (collector) | http://localhost:8889/metrics |

## 4. Generar tráfico

### 4.1. Manualmente

En PowerShell:

```powershell
curl http://localhost:8000/health
curl "http://localhost:8000/work?delay_ms=300"
curl http://localhost:8000/users/1
curl http://localhost:8000/users/0
curl http://localhost:8000/error
```

En bash:

```bash
curl -s http://localhost:8000/health
curl -s "http://localhost:8000/work?delay_ms=300"
curl -s http://localhost:8000/users/1
curl -s http://localhost:8000/users/0
curl -s http://localhost:8000/error
```

Qué genera cada endpoint:

- `GET /health` — span corto y log de comprobación.
- `GET /work?delay_ms=300` — latencia controlada y span hijo `simulate.work`.
- `GET /users/{id}` — span HTTP + span hijo `db.query` simulado (`user_id <= 0` responde 400).
- `GET /error` — excepción 500, span en error y log de stacktrace.

### 4.2. A través del *generate_metrics.py*

Al arrancar docker compose, también arranca un contenedor que lo único que hace es realizar llamadas a los distintos endpoints de la aplicación para generar tráfico y métricas.


## 5. Qué mirar

### 5.1. Trazas (Jaeger)

1. Abre http://localhost:16686
2. Service: `fastapi-demo`
3. Find Traces

En `/work` y `/users/{id}` debe verse un span padre HTTP y un span hijo. En `/error` el span queda marcado como error.

Copia un `trace_id` de un log (abajo) y pégalo en Jaeger para correlacionar.

### 5.2. Métricas (Prometheus)

1. Abre http://localhost:9090
2. Prueba consultas como:

```promql
demo_http_requests_total
demo_http_errors_total
demo_http_request_duration_seconds_bucket
```

El exporter de Prometheus del collector convierte los puntos (`.`) en `_`. Si un nombre no aparece, revisa http://localhost:8889/metrics.

Espera unos segundos tras el tráfico: la app exporta métricas cada 5s.

### 5.3. Grafana

1. Abre http://localhost:3000
2. Loggearse la primera vez con admin/admin
3. Establecer una contraseña
4. Añadir dos DataSources:
    1. De tipo Prometheus con URL de conexión http://prometheus:9090
    2. De tipo Jaeger con URL de conexión http://jaeger:16686

### 5.4. Logs

Stdout de la app (JSON con `trace_id` / `span_id`):

```bash
docker compose logs -f app
```

Logs OTLP que recibe el collector:

```bash
docker compose logs -f otel-collector
```

El `trace_id` del JSON de la app debe coincidir con la traza en Jaeger.

## 6. Parar

```bash
docker compose down
```

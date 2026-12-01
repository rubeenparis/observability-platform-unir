# Plataforma de observabilidad (OTEL + FastAPI + Jaeger + Prometheus + Loki + Grafana)

Demo mínima para entender **trazas**, **métricas** y **logs** con OpenTelemetry, y consultarlos desde Grafana.

## 1. Arquitectura

```
Cliente HTTP
    -> FastAPI (instrumentada con OpenTelemetry)
        -> OTEL Collector (OTLP)
            -> Jaeger (trazas)
            -> Prometheus (métricas, scrape del exporter)
            -> Loki (logs, OTLP/HTTP)

Grafana -> consulta Jaeger, Prometheus y Loki
```

La aplicación no habla con Jaeger, Prometheus ni Loki: exporta todo por **OTLP** al collector. Además, escribe sus logs en la consola en formato JSON.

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
| Grafana | http://localhost:3000 |

Loki no tiene interfaz web propia: sus logs se consultan desde Grafana. Su API está en http://localhost:3100 (por ejemplo, http://localhost:3100/ready indica si está listo).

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

Las fuentes de datos de Prometheus, Jaeger y Loki se configuran automáticamente al arrancar, a partir de `grafana/provisioning/datasources/datasources.yaml`. Para cambiarlas, edita ese fichero y ejecuta `docker compose restart grafana`.

### 5.4. Logs (Loki)

1. En Grafana, abre **Explore** y selecciona la fuente de datos **Loki**
2. Cambia el editor a modo **Code** y prueba consultas como:

```logql
# Todos los logs de la app
{service_name="fastapi-demo"}

# Solo errores
{service_name="fastapi-demo"} | severity_text="ERROR"

# Solo avisos: el WARNING de Python se guarda como WARN
{service_name="fastapi-demo"} | severity_text="WARN"

# Logs de una traza concreta
{service_name="fastapi-demo"} | trace_id="<trace_id>"

# Número de logs por nivel en cada minuto
sum by (severity_text) (count_over_time({service_name="fastapi-demo"}[1m]))
```

`service_name` es la única etiqueta indexada, por eso va entre llaves. Los demás atributos (`severity_text`, `trace_id`, `span_id`, `exception_stacktrace`...) son metadatos estructurados y se filtran después de `|`.

Para ir de un log a su traza, despliega el log y pulsa **Ver traza en Jaeger**.

Se envían a Loki los logs de la app de nivel `INFO` o superior, pero no los de Uvicorn (por ejemplo, los accesos HTTP). Se conservan 7 días, según `retention_period` en `loki-config.yaml`.

También se pueden ver en la consola de la app (JSON con `trace_id` / `span_id`):

```bash
docker compose logs -f app
```

Para ver los logs que recibe el collector, añade `debug` a los exporters del pipeline `logs` en `otel-collector-config.yaml`, reinícialo y consulta su consola:

```bash
docker compose restart otel-collector
docker compose logs -f otel-collector
```

## 6. Parar

```bash
docker compose down
```

Este comando conserva los logs de Loki y los datos de Grafana en sus volúmenes. Para borrarlos también, usa `docker compose down -v`.

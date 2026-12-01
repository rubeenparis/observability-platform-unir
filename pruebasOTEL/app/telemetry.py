import json
import logging
import os
from datetime import datetime, timezone

# APIs de OpenTelemetry para trabajar con métricas y trazas.
from opentelemetry import metrics, trace

# Permite establecer el proveedor global de logs de OpenTelemetry.
from opentelemetry._logs import set_logger_provider

# Exportadores OTLP mediante gRPC.
# Envían logs, métricas y trazas al OpenTelemetry Collector.
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

# Instrumentación automática de las peticiones HTTP de FastAPI.
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

# Instrumentación del módulo logging de Python.
from opentelemetry.instrumentation.logging import LoggingInstrumentor

# Handler que convierte los logs de Python en registros OpenTelemetry.
# Sustituye al LoggingHandler del SDK, obsoleto desde la versión 1.40.0.
from opentelemetry.instrumentation.logging.handler import LoggingHandler

# Componentes para gestionar y procesar logs.
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor

# Componentes para gestionar y exportar métricas.
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader

# Permite identificar el servicio que genera la telemetría.
from opentelemetry.sdk.resources import Resource

# Componentes para gestionar y exportar trazas.
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


# ============================================================
# FORMATEADOR DE LOGS EN JSON
# ============================================================

class JsonLogFormatter(logging.Formatter):
    """
    Convierte los logs estándar de Python a formato JSON.

    Añade trace_id y span_id para poder relacionar los logs
    con las trazas distribuidas almacenadas en Jaeger.
    """

    def format(self, record: logging.LogRecord) -> str:

        # Obtiene el span activo en el contexto de ejecución.
        # Si no existe un span activo, el contexto será inválido.
        span = trace.get_current_span()

        # Extrae la información de contexto del span:
        # trace_id, span_id y otros identificadores.
        ctx = span.get_span_context()

        # Construye un diccionario con la información del log.
        payload = {

            # Fecha y hora actual en UTC, en formato ISO 8601.
            "timestamp": datetime.now(timezone.utc).isoformat(),

            # Nivel del log: DEBUG, INFO, WARNING, ERROR, etc.
            "level": record.levelname,

            # Nombre del logger que ha generado el mensaje.
            "logger": record.name,

            # Mensaje del log, con sus argumentos ya interpolados.
            "message": record.getMessage(),

            # Identificador de la traza a la que pertenece el log.
            # Se representa como hexadecimal de 32 caracteres.
            # Si no existe un contexto válido, será None.
            "trace_id": format(ctx.trace_id, "032x") if ctx.is_valid else None,

            # Identificador del span asociado al log.
            # Se representa como hexadecimal de 16 caracteres.
            "span_id": format(ctx.span_id, "016x") if ctx.is_valid else None,
        }

        # Si el log incluye una excepción, incorpora el traceback.
        # Por ejemplo, cuando se utiliza logging.exception().
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        # Convierte el diccionario a una cadena JSON.
        # ensure_ascii=False permite conservar caracteres como ñ y tildes.
        return json.dumps(payload, ensure_ascii=False)


# ============================================================
# CONFIGURACIÓN GENERAL DE OPENTELEMETRY
# ============================================================
def setup_telemetry() -> None:

    service_name = os.getenv("OTEL_SERVICE_NAME", "fastapi-demo")

    # Dirección del OpenTelemetry Collector. Por defecto, puerto 4317
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")

    # Intervalo de exportación de métricas, en milisegundos. Por defecto, cada 5 segundos
    export_interval = int(os.getenv("OTEL_METRIC_EXPORT_INTERVAL", "5000"))

    # --------------------------------------------------------
    # 1. IDENTIFICACIÓN DEL SERVICIO (RESOURCE)
    # --------------------------------------------------------

    # Resource define los atributos que identifican al servicio.
    # Estos atributos acompañarán a las trazas, métricas y logs.
    #
    # Permite distinguir en el Collector los datos procedentes de diferentes microservicios.
    resource = Resource.create(
        {
            "service.name": service_name,
            "service.version": "0.1.0",
        }
    )

    # --------------------------------------------------------
    # 2. CONFIGURACIÓN DE TRAZAS (TRACES)
    # --------------------------------------------------------

    # Crea el proveedor encargado de gestionar los spans generados por la aplicación.
    tracer_provider = TracerProvider(resource=resource)

    # Configura el procesamiento y la exportación de trazas.
    tracer_provider.add_span_processor(

        # BatchSpanProcessor agrupa varios spans en lotes para reducir el número de envíos al Collector.
        BatchSpanProcessor(

            # Exporta los spans mediante OTLP/gRPC.
            # insecure=True desactiva TLS para esta conexión.
            # Es apropiado únicamente en entornos de confianza.
            OTLPSpanExporter(
                endpoint=endpoint,
                insecure=True
            )
        )
    )

    # Registra el proveedor como proveedor global de trazas.
    # A partir de aquí, la API trace utilizará este proveedor.
    trace.set_tracer_provider(tracer_provider)

    # --------------------------------------------------------
    # 3. CONFIGURACIÓN DE MÉTRICAS (METRICS)
    # --------------------------------------------------------

    # Crea un lector que exportará periódicamente las métricas.
    metric_reader = PeriodicExportingMetricReader(

        # Exportador OTLP/gRPC para enviar las métricas al OpenTelemetry Collector.
        OTLPMetricExporter(
            endpoint=endpoint,
            insecure=True
        ),

        # Frecuencia de exportación en milisegundos.
        export_interval_millis=export_interval,
    )

    # Crea el proveedor de métricas.
    # Asocia el recurso del servicio y el lector periódico.
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[metric_reader]
    )

    # Registra el proveedor global de métricas.
    metrics.set_meter_provider(meter_provider)

    # --------------------------------------------------------
    # 4. CONFIGURACIÓN DE LOGS (LOGS)
    # --------------------------------------------------------

    # Crea el proveedor de logs de OpenTelemetry.
    logger_provider = LoggerProvider(resource=resource)

    # Configura el procesamiento y la exportación de logs.
    logger_provider.add_log_record_processor(

        # Agrupa los registros en lotes antes de exportarlos.
        BatchLogRecordProcessor(

            # Envía los logs mediante OTLP/gRPC al Collector.
            OTLPLogExporter(
                endpoint=endpoint,
                insecure=True
            )
        )
    )

    # Registra el proveedor global de logs de OpenTelemetry.
    set_logger_provider(logger_provider)

    # --------------------------------------------------------
    # 5. INSTRUMENTACIÓN DEL LOGGING DE PYTHON
    # --------------------------------------------------------

    # Instrumenta el módulo logging estándar de Python.
    #
    # Permite incorporar datos del contexto de trazabilidad
    # en los LogRecord, como otelTraceID y otelSpanID.
    #
    # set_logging_format=False indica que OpenTelemetry no debe sustituir el formato de logging existente.
    #
    # enable_log_auto_instrumentation=False evita que se añada automáticamente
    # otro LoggingHandler. El nuestro se añade en el paso 8; con ambos activos,
    # cada log se enviaría dos veces.
    LoggingInstrumentor().instrument(
        set_logging_format=False,
        enable_log_auto_instrumentation=False
    )

    # --------------------------------------------------------
    # 6. CONFIGURACIÓN DEL LOGGER PRINCIPAL
    # --------------------------------------------------------

    # Obtiene el logger raíz de Python.
    # Los logs de otros loggers pueden propagarse hasta él.
    root = logging.getLogger()

    # Establece INFO como nivel mínimo de registro.
    # Se procesarán INFO, WARNING, ERROR y CRITICAL, descartando mensajes DEBUG
    root.setLevel(logging.INFO)

    # Elimina los handlers previamente configurados.
    # Evita duplicidades, pero también elimina cualquier
    # handler instalado anteriormente por otra librería.
    root.handlers.clear()

    # --------------------------------------------------------
    # 7. HANDLER PARA LA CONSOLA DE DOCKER
    # --------------------------------------------------------

    # Crea un handler para escribir los logs en consola.
    #
    # IMPORTANTE: StreamHandler() sin argumentos escribe
    # por defecto en stderr, no en stdout.
    # Docker recoge tanto stdout como stderr.
    stdout_handler = logging.StreamHandler()

    # Aplica nuestro formateador JSON.
    # Así los logs de Docker tendrán un formato estructurado.
    stdout_handler.setFormatter(JsonLogFormatter())

    # Añade el handler al logger raíz.
    # Los mensajes aparecerán en "docker logs".
    root.addHandler(stdout_handler)

    # --------------------------------------------------------
    # 8. HANDLER PARA OPENTELEMETRY
    # --------------------------------------------------------

    # Añade un segundo handler al logger raíz.
    #
    # Este handler convierte los LogRecord de Python en
    # registros OpenTelemetry y los entrega al LoggerProvider.
    #
    # El BatchLogRecordProcessor se encargará de exportarlos
    # posteriormente al Collector.
    root.addHandler(
        LoggingHandler(
            level=logging.INFO,
            logger_provider=logger_provider
        )
    )

    # RESULTADO:
    #
    # logging.info("Pedido creado")
    #          |
    #          +--> StreamHandler
    #          |        |
    #          |        +--> JSON en consola / Docker
    #          |
    #          +--> LoggingHandler
    #                   |
    #                   +--> LoggerProvider
    #                            |
    #                            +--> BatchLogRecordProcessor
    #                                      |
    #                                      +--> OTLP Collector
    #                                               |
    #                                               +--> Loki


# ============================================================
# INSTRUMENTACIÓN AUTOMÁTICA DE FASTAPI
# ============================================================

def instrument_app(app) -> None:

    # Instrumenta automáticamente una aplicación FastAPI.
    #
    # Genera spans para las peticiones HTTP recibidas.
    # Permite medir duración, códigos HTTP y otros atributos.
    #
    # También facilita la propagación del contexto de trazas
    # cuando se integra con otros servicios instrumentados.
    FastAPIInstrumentor.instrument_app(app)


# ============================================================
# OBTENCIÓN DE TRACERS
# ============================================================

def get_tracer():

    # Devuelve un Tracer para crear spans manualmente.
    #
    # Por ejemplo, para medir operaciones de negocio:
    #
    # with get_tracer().start_as_current_span("procesar_pedido"):
    #     procesar_pedido()
    #
    # "fastapi-demo" identifica la librería o módulo
    # de instrumentación, no necesariamente el servicio.
    return trace.get_tracer("fastapi-demo")


# ============================================================
# OBTENCIÓN DE METERS
# ============================================================

def get_meter():

    # Devuelve un Meter para definir métricas personalizadas.
    #
    # Por ejemplo, un contador de pedidos:
    #
    # meter = get_meter()
    # counter = meter.create_counter("orders.created")
    # counter.add(1)
    #
    # Las métricas se exportarán mediante el MeterProvider
    # configurado anteriormente.
    return metrics.get_meter("fastapi-demo")
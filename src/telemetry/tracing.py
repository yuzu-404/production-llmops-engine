import os
import time
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

provider = TracerProvider(resource=Resource.create({
    "service.name": "production-llmops-engine", "openinference.project.name": "week10"}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(headers={"Authorization": "Bearer " + os.environ["PHOENIX_API_KEY"]} if os.getenv("PHOENIX_API_KEY") else {}, endpoint=os.getenv(
    "OTLP_ENDPOINT", "http://phoenix:6006/v1/traces"))))
tracer = provider.get_tracer(__name__)


@contextmanager
def stage(name, rows, request_start):
    start = time.perf_counter()
    with tracer.start_as_current_span(name) as span:
        try:
            yield span
        finally:
            rows.append({"span": name, "start_ms": round((start-request_start)*1000, 3), "ms": round((time.perf_counter()-start)*1000, 2)})

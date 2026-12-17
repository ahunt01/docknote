"""Local-only live tool tracing using Future AGI's OpenTelemetry provider."""
from typing import Any, Callable
from fi_instrumentation import register
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

class _MemoryExporter(SpanExporter):
    def __init__(self) -> None:
        self.items: list[Any] = []
    def export(self, spans: Any) -> SpanExportResult:
        self.items.extend(spans)
        return SpanExportResult.SUCCESS
    def shutdown(self) -> None:
        pass
    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        return True

def traced(fn: Callable) -> dict[str, Any]:
    """Trace a complete decision and its real child calls in one local provider."""
    exporter = _MemoryExporter()
    provider = register(project_name="Docknote", project_version_name="receiving-1",
                        span_exporter=exporter, batch=False, set_global_tracer_provider=False,
                        verbose=False)
    try:
        tracer = provider.get_tracer("docknote")
        def call(name, tool):
            with tracer.start_as_current_span(name):
                return tool()
        with tracer.start_as_current_span("Review delivery"):
            value = fn(call)
        root = exporter.items[-1]
        if root.name != "Review delivery" or root.parent is not None:
            raise RuntimeError("Unexpected root span")
        spans = []
        for s in exporter.items:
            if s is not root and s.parent.span_id != root.context.span_id:
                raise RuntimeError("Disconnected trace")
            spans.append({"name": s.name,
                          "duration_ms": round((s.end_time - s.start_time) / 1_000_000, 3),
                          "status": s.status.status_code.name,
                          "parent": "Review delivery" if s is not root else None})
        return {"value": value, "spans": spans}
    finally:
        provider.shutdown()

from typing import Literal

import structlog
from opentelemetry.sdk.resources import OTELResourceDetector
from pydantic import AnyHttpUrl, Field, PrivateAttr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.project import PROJECT_SLUG

logger = structlog.get_logger(__name__)

Signal = Literal["traces", "metrics", "logs"]
SIGNALS: tuple[Signal, ...] = ("traces", "metrics", "logs")
KNOWN_EXPORTERS: dict[Signal, set[str]] = {
    "traces": {"otlp"},
    "metrics": {"otlp", "prometheus"},
    "logs": {"otlp"},
}
DEFAULT_TIMEOUT_SECONDS = 5.0


def resource_service_name() -> str:
    detected = OTELResourceDetector().detect().attributes.get("service.name")
    return str(detected) if detected else PROJECT_SLUG


class TelemetrySettings(BaseSettings):
    # An empty OpenTelemetry variable means unset; a rejected value may carry a credential.
    model_config = SettingsConfigDict(env_ignore_empty=True, hide_input_in_errors=True)

    traces_exporter: str = Field("otlp", validation_alias="OTEL_TRACES_EXPORTER")
    metrics_exporter: str = Field("otlp", validation_alias="OTEL_METRICS_EXPORTER")
    logs_exporter: str = Field("otlp", validation_alias="OTEL_LOGS_EXPORTER")
    endpoint: str | None = Field(None, validation_alias="OTEL_EXPORTER_OTLP_ENDPOINT")
    traces_endpoint: str | None = Field(
        None, validation_alias="OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"
    )
    metrics_endpoint: str | None = Field(
        None, validation_alias="OTEL_EXPORTER_OTLP_METRICS_ENDPOINT"
    )
    logs_endpoint: str | None = Field(
        None, validation_alias="OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"
    )
    timeout: float | None = Field(None, validation_alias="OTEL_EXPORTER_OTLP_TIMEOUT")
    traces_timeout: float | None = Field(
        None, validation_alias="OTEL_EXPORTER_OTLP_TRACES_TIMEOUT"
    )
    metrics_timeout: float | None = Field(
        None, validation_alias="OTEL_EXPORTER_OTLP_METRICS_TIMEOUT"
    )
    logs_timeout: float | None = Field(
        None, validation_alias="OTEL_EXPORTER_OTLP_LOGS_TIMEOUT"
    )
    service_name: str = Field(
        default_factory=resource_service_name, validation_alias="OTEL_SERVICE_NAME"
    )
    frontend_logs_endpoint: AnyHttpUrl | None = Field(
        None, validation_alias="FRONTEND_OTEL_LOGS_ENDPOINT"
    )
    frontend_traces_endpoint: AnyHttpUrl | None = Field(
        None, validation_alias="FRONTEND_OTEL_TRACES_ENDPOINT"
    )

    _exporters: dict[Signal, frozenset[str]] = PrivateAttr(default_factory=dict)

    @field_validator("frontend_logs_endpoint", "frontend_traces_endpoint")
    @classmethod
    def without_credentials(cls, value: AnyHttpUrl | None) -> AnyHttpUrl | None:
        if value is not None and (value.username or value.password):
            raise ValueError("must not carry credentials")
        return value

    def model_post_init(self, context: object) -> None:
        for signal in SIGNALS:
            variable = f"OTEL_{signal.upper()}_EXPORTER"
            names = [
                name.strip()
                for name in getattr(self, f"{signal}_exporter").lower().split(",")
            ]
            names = [name for name in names if name]
            if "none" in names:
                self._exporters[signal] = frozenset()
                continue
            for name in names:
                if name not in KNOWN_EXPORTERS[signal]:
                    logger.warning(
                        "unknown OpenTelemetry exporter ignored",
                        variable=variable,
                        value=name,
                    )
            self._exporters[signal] = frozenset(names) & KNOWN_EXPORTERS[signal]

    def exporters(self, signal: Signal) -> frozenset[str]:
        return self._exporters[signal]

    def otlp_active(self, signal: Signal) -> bool:
        return "otlp" in self._exporters[signal] and bool(
            getattr(self, f"{signal}_endpoint") or self.endpoint
        )

    @property
    def prometheus_active(self) -> bool:
        return "prometheus" in self._exporters["metrics"]

    def runtime_config(self) -> dict[str, dict[str, str | None]]:
        def public(url: AnyHttpUrl | None) -> str | None:
            return None if url is None else str(url)

        return {
            "telemetry": {
                "logsEndpoint": public(self.frontend_logs_endpoint),
                "tracesEndpoint": public(self.frontend_traces_endpoint),
                "serviceName": self.service_name,
            }
        }

    def otlp_timeout(self, signal: Signal) -> float:
        return (
            getattr(self, f"{signal}_timeout")
            or self.timeout
            or DEFAULT_TIMEOUT_SECONDS
        )

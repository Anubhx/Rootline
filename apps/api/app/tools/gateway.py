"""The tool gateway: allowlist, input validation, call budget, audit. Read-only by construction.

Three outcomes are kept apart on purpose, because mixing them is how an agent
convinces itself nothing is wrong:
  empty        the query worked and matched nothing, in a window that was fully collected
  no_coverage  nobody was collecting this data, so silence means nothing
  failed       the call itself did not work
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError

from app.domain import Commit, Deployment, LogRecord, MetricPoint, Service, Span
from app.store import TelemetryStore

T = TypeVar("T")

MAX_WINDOW = timedelta(hours=2)
MAX_LIMIT = 200
DEFAULT_MAX_CALLS = 20
Status = Literal["ok", "empty", "no_coverage", "failed"]


class ToolResult(BaseModel, Generic[T]):
    tool: str
    status: Status
    records: tuple[T, ...] = ()
    query: dict[str, Any] = Field(default_factory=dict)
    truncated: bool = False
    partial_coverage: bool = False
    error: str | None = None


class AuditEntry(BaseModel):
    seq: int
    tool: str
    status: Status
    error: str | None
    n_records: int


def _aware(v: datetime) -> datetime:
    if v.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return v


Aware = Annotated[datetime, AfterValidator(_aware)]


class _Window(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: str
    start: Aware
    end: Aware

    def check_window(self) -> None:
        if self.end <= self.start:
            raise ValueError("window: end must be after start")
        if self.end - self.start > MAX_WINDOW:
            raise ValueError("window: longer than 2 hours")


class LogsIn(_Window):
    level: Literal["DEBUG", "INFO", "WARN", "ERROR"] | None = None
    contains: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=100, ge=1, le=MAX_LIMIT)


class MetricsIn(_Window):
    metric: str


class TracesIn(_Window):
    status: Literal["ok", "error"] | None = None
    limit: int = Field(default=50, ge=1, le=MAX_LIMIT)


class DeploysIn(_Window):
    pass


class CommitsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: str
    sha: str | None = None
    start: Aware | None = None
    end: Aware | None = None


class ServiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: str


ALL_TOOLS = (
    "get_logs",
    "get_metrics",
    "get_traces",
    "get_deployments",
    "get_commits",
    "get_service",
)


class ToolGateway:
    def __init__(
        self,
        store: TelemetryStore,
        allowed: set[str] | None = None,
        max_calls: int = DEFAULT_MAX_CALLS,
    ) -> None:
        self._store = store
        self._allowed = set(ALL_TOOLS) if allowed is None else allowed & set(ALL_TOOLS)
        self.max_calls = max_calls
        self.audit: list[AuditEntry] = []

    # ---- entry point -------------------------------------------------------------
    def call(self, tool: str, **kwargs: Any) -> ToolResult[Any]:
        result = self._dispatch(tool, kwargs)
        self.audit.append(
            AuditEntry(
                seq=len(self.audit) + 1,
                tool=tool,
                status=result.status,
                error=result.error,
                n_records=len(result.records),
            )
        )
        return result

    def _fail(self, tool: str, error: str, query: dict[str, Any] | None = None) -> ToolResult[Any]:
        return ToolResult(tool=tool, status="failed", error=error, query=query or {})

    def _dispatch(self, tool: str, kwargs: dict[str, Any]) -> ToolResult[Any]:
        if tool not in self._allowed:
            return self._fail(tool, "tool_not_allowed")
        executed = sum(1 for a in self.audit if a.error not in ("tool_not_allowed",))
        if executed >= self.max_calls:
            return self._fail(tool, "tool_budget_exhausted")
        try:
            return getattr(self, f"_{tool}")(kwargs)
        except ValidationError as exc:
            msgs = "; ".join(e["msg"].removeprefix("Value error, ") for e in exc.errors())
            return self._fail(tool, f"invalid_input: {msgs}")
        except ValueError as exc:
            return self._fail(tool, f"invalid_input: {exc}")
        except Exception as exc:  # noqa: BLE001 - a broken tool must surface as failed
            return self._fail(tool, f"tool_error: {type(exc).__name__}")

    # ---- helpers -----------------------------------------------------------------
    def _known(self, service: str) -> None:
        if service not in self._store.service_names():
            raise ValueError(f"unknown service {service!r}")

    def _finish(
        self, tool: str, source: Any, inp: _Window, rows: list[Any], truncated: bool = False
    ) -> ToolResult[Any]:
        cov = self._store.coverage(inp.service, source, inp.start, inp.end)
        query = inp.model_dump(mode="json")
        if cov == "none" or (not rows and cov != "full"):
            return ToolResult(tool=tool, status="no_coverage", query=query)
        if not rows:
            return ToolResult(tool=tool, status="empty", query=query)
        return ToolResult(
            tool=tool,
            status="ok",
            records=tuple(rows),
            query=query,
            truncated=truncated,
            partial_coverage=cov == "partial",
        )

    # ---- tools -------------------------------------------------------------------
    def _get_logs(self, kw: dict[str, Any]) -> ToolResult[LogRecord]:
        inp = LogsIn(**kw)
        inp.check_window()
        self._known(inp.service)
        rows, more = self._store.logs(inp.service, inp.start, inp.end, inp.level, inp.contains, inp.limit)
        return self._finish("get_logs", "logs", inp, rows, more)

    def _get_metrics(self, kw: dict[str, Any]) -> ToolResult[MetricPoint]:
        inp = MetricsIn(**kw)
        inp.check_window()
        self._known(inp.service)
        if inp.metric not in self._store.metric_names():
            raise ValueError(f"unknown metric {inp.metric!r}")
        rows = self._store.metrics(inp.service, inp.metric, inp.start, inp.end)
        return self._finish("get_metrics", "metrics", inp, rows)

    def _get_traces(self, kw: dict[str, Any]) -> ToolResult[Span]:
        inp = TracesIn(**kw)
        inp.check_window()
        self._known(inp.service)
        rows, more = self._store.spans(inp.service, inp.start, inp.end, inp.status, inp.limit)
        return self._finish("get_traces", "traces", inp, rows, more)

    def _get_deployments(self, kw: dict[str, Any]) -> ToolResult[Deployment]:
        inp = DeploysIn(**kw)
        inp.check_window()
        self._known(inp.service)
        rows = self._store.deployments(inp.service, inp.start, inp.end)
        return self._finish("get_deployments", "deployments", inp, rows)

    def _get_commits(self, kw: dict[str, Any]) -> ToolResult[Commit]:
        inp = CommitsIn(**kw)
        self._known(inp.service)
        if inp.sha is None and (inp.start is None or inp.end is None):
            raise ValueError("give a sha, or both start and end")
        if inp.start and inp.end and inp.end <= inp.start:
            raise ValueError("window: end must be after start")
        rows = self._store.commits(inp.service, inp.sha, inp.start, inp.end)
        query = inp.model_dump(mode="json")
        if not rows:
            return ToolResult(tool="get_commits", status="empty", query=query)
        return ToolResult(tool="get_commits", status="ok", records=tuple(rows), query=query)

    def _get_service(self, kw: dict[str, Any]) -> ToolResult[Service]:
        inp = ServiceIn(**kw)
        svc = self._store.get_service(inp.service)
        if svc is None:
            raise ValueError(f"unknown service {inp.service!r}")
        return ToolResult(tool="get_service", status="ok", records=(svc,), query=inp.model_dump())

"""Match rules and phase schedule for the Override session host.

Rules mirror the match-setup knobs exposed by VSim 2 (autonomous period on/off,
auton/driver period lengths, infinite time, heading offset) and live in
calibration.yaml under `match`. Legacy sessions (rules disabled) keep the
original single-phase behavior driven only by `--autonomous` and
`--duration-ms`.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

PHASE_DISABLED = "disabled"
PHASE_AUTONOMOUS = "autonomous"
PHASE_DRIVER = "driver"
PHASE_ENDED = "ended"

DEFAULT_AUTON_MS = 15000
DEFAULT_DRIVER_MS = 105000


@dataclass(frozen=True)
class MatchRules:
    enabled: bool = False
    autonomous_enabled: bool = True
    auton_ms: int = DEFAULT_AUTON_MS
    driver_ms: int = DEFAULT_DRIVER_MS
    infinite_time: bool = False
    heading_offset_deg: float = 0.0

    @classmethod
    def from_config(cls, calib: dict) -> "MatchRules":
        raw = calib.get("match") or {}
        if not isinstance(raw, dict):
            raise ValueError("calibration match section must be a mapping")
        rules = cls(
            enabled=bool(raw.get("enabled", False)),
            autonomous_enabled=bool(raw.get("autonomous_enabled", True)),
            auton_ms=int(raw.get("auton_ms", DEFAULT_AUTON_MS)),
            driver_ms=int(raw.get("driver_ms", DEFAULT_DRIVER_MS)),
            infinite_time=bool(raw.get("infinite_time", False)),
            heading_offset_deg=float(raw.get("heading_offset_deg", 0.0)),
        )
        rules.validate()
        return rules

    def validate(self) -> None:
        if self.auton_ms < 0:
            raise ValueError("match.auton_ms must be >= 0")
        if self.driver_ms < 0:
            raise ValueError("match.driver_ms must be >= 0")
        if not -180.0 <= self.heading_offset_deg <= 180.0:
            raise ValueError("match.heading_offset_deg must be within [-180, 180]")

    def with_overrides(
        self,
        *,
        enabled: bool | None = None,
        autonomous_enabled: bool | None = None,
        auton_ms: int | None = None,
        driver_ms: int | None = None,
        infinite_time: bool | None = None,
        heading_offset_deg: float | None = None,
    ) -> "MatchRules":
        updates: dict[str, object] = {}
        if enabled is not None:
            updates["enabled"] = bool(enabled)
        if autonomous_enabled is not None:
            updates["autonomous_enabled"] = bool(autonomous_enabled)
        if auton_ms is not None:
            updates["auton_ms"] = int(auton_ms)
        if driver_ms is not None:
            updates["driver_ms"] = int(driver_ms)
        if infinite_time is not None:
            updates["infinite_time"] = bool(infinite_time)
        if heading_offset_deg is not None:
            updates["heading_offset_deg"] = float(heading_offset_deg)
        resolved = replace(self, **updates)
        resolved.validate()
        return resolved

    def to_summary(self) -> dict:
        return {
            "enabled": self.enabled,
            "autonomous_enabled": self.autonomous_enabled,
            "auton_ms": self.auton_ms,
            "driver_ms": self.driver_ms,
            "infinite_time": self.infinite_time,
            "heading_offset_deg": self.heading_offset_deg,
        }


@dataclass(frozen=True)
class Phase:
    name: str
    start_ms: int
    end_ms: int | None


@dataclass(frozen=True)
class Schedule:
    phases: tuple[Phase, ...]
    end_ms: int | None

    def phase_at(self, now_ms: int) -> str:
        if self.end_ms is not None and now_ms >= self.end_ms:
            return PHASE_ENDED
        for phase in self.phases:
            if phase.start_ms <= now_ms and (phase.end_ms is None or now_ms < phase.end_ms):
                return phase.name
        return PHASE_ENDED

    def to_summary(self) -> list[dict]:
        return [
            {"phase": phase.name, "start_ms": phase.start_ms, "end_ms": phase.end_ms}
            for phase in self.phases
        ]


def build_schedule(
    rules: MatchRules,
    *,
    selection_end_ms: int,
    autonomous_requested: bool,
    duration_ms: int | None,
) -> Schedule:
    if selection_end_ms < 0:
        raise ValueError("selection_end_ms must be >= 0")
    if duration_ms is not None and duration_ms < 0:
        raise ValueError("duration_ms must be >= 0")
    phases: list[Phase] = []
    cursor = selection_end_ms
    if selection_end_ms > 0:
        phases.append(Phase(PHASE_DISABLED, 0, selection_end_ms))
    if not rules.enabled:
        run_ms = 3000 if duration_ms is None else duration_ms
        mode = PHASE_AUTONOMOUS if autonomous_requested else PHASE_DRIVER
        end = cursor + run_ms
        phases.append(Phase(mode, cursor, end))
        return Schedule(tuple(phases), end)
    if rules.autonomous_enabled and rules.auton_ms > 0:
        phases.append(Phase(PHASE_AUTONOMOUS, cursor, cursor + rules.auton_ms))
        cursor += rules.auton_ms
    if rules.driver_ms > 0:
        phases.append(Phase(PHASE_DRIVER, cursor, cursor + rules.driver_ms))
        cursor += rules.driver_ms
    if rules.infinite_time and phases:
        last = phases[-1]
        phases[-1] = Phase(last.name, last.start_ms, None)
    natural_end = None if rules.infinite_time else cursor
    if duration_ms is not None:
        cap = selection_end_ms + duration_ms
        end = cap if natural_end is None else min(natural_end, cap)
    else:
        end = natural_end
    return Schedule(tuple(phases), end)

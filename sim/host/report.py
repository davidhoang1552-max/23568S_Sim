"""Summarize session command logs into a side-by-side run report.

Logs are scanned in parallel with a thread pool; results keep the sorted
input order so reports are deterministic. Telemetry and real logs are skipped
when scanning directories because they do not carry top-level `mv` commands.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SIM_ROOT = Path(__file__).resolve().parents[1]


def load_records(path: Path) -> list[dict]:
    records = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            text = line.strip()
            if not text:
                continue
            try:
                record = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"{path}:{line_no}: record must be an object")
            records.append(record)
    return records


def summarize_records(records: list[dict], name: str = "run") -> dict:
    if not records:
        raise ValueError(f"{name}: no records")
    for index, record in enumerate(records):
        if "mv" not in record or "t" not in record:
            raise ValueError(f"{name}: record {index} missing mv or t")
    times = [int(record["t"]) for record in records]
    phases: dict[str, dict] = {}
    phase_order: list[str] = []
    active_ports: set[int] = set()
    max_abs_mv = 0
    motor_active_states = 0
    adi_values: list[int] = []
    adi_changes = 0
    for record in records:
        mv = [int(value) for value in record["mv"]]
        if any(mv):
            motor_active_states += 1
            for port, value in enumerate(mv):
                if value:
                    active_ports.add(port)
                    max_abs_mv = max(max_abs_mv, abs(value))
        adi = int(record.get("adi", 0))
        if not adi_values or adi_values[-1] != adi:
            if adi_values:
                adi_changes += 1
            adi_values.append(adi)
        t = int(record["t"])
        phase = str(record.get("phase", "legacy"))
        if phase not in phases:
            phases[phase] = {"states": 0, "start_ms": t, "end_ms": t}
            phase_order.append(phase)
        entry = phases[phase]
        entry["states"] += 1
        entry["start_ms"] = min(entry["start_ms"], t)
        entry["end_ms"] = max(entry["end_ms"], t)
    return {
        "name": name,
        "states": len(records),
        "start_ms": times[0],
        "end_ms": times[-1],
        "duration_ms": times[-1] - times[0],
        "phases": {phase: phases[phase] for phase in phase_order},
        "max_abs_mv": max_abs_mv,
        "motor_active_states": motor_active_states,
        "motor_active_fraction": round(motor_active_states / len(records), 4),
        "active_ports": sorted(active_ports),
        "adi_changes": adi_changes,
        "adi_values": adi_values,
        "last_mv": [int(value) for value in records[-1]["mv"]],
        "last_adi": int(records[-1].get("adi", 0)),
    }


def summarize_log(path: Path) -> dict:
    return summarize_records(load_records(path), name=path.name)


def _is_command_log(path: Path) -> bool:
    if path.name.endswith(".telemetry.jsonl") or path.name.endswith(".real.jsonl"):
        return False
    try:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                text = line.strip()
                if text:
                    record = json.loads(text)
                    return isinstance(record, dict) and "mv" in record and "t" in record
    except (OSError, json.JSONDecodeError):
        return False
    return False


def collect_logs(targets: list[str], pattern: str = "*.jsonl") -> list[Path]:
    paths: list[Path] = []
    for raw in targets:
        target = Path(raw)
        if target.is_dir():
            paths.extend(sorted(p for p in target.glob(pattern) if p.is_file() and _is_command_log(p)))
        elif target.is_file():
            paths.append(target)
        else:
            raise FileNotFoundError(f"report input not found: {raw}")
    return paths


def build_report(
    targets: list[str],
    pattern: str = "*.jsonl",
    max_workers: int | None = None,
) -> list[dict]:
    paths = collect_logs(targets, pattern)
    if not paths:
        return []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(pool.map(summarize_log, paths))


def _format_phases(phases: dict) -> str:
    parts = []
    for name, entry in phases.items():
        parts.append(f"{name}:{entry['states']}")
    return ",".join(parts) if parts else "-"


def render_table(reports: list[dict]) -> str:
    headers = ["run", "states", "end_ms", "phases", "max_mv", "ports", "adi", "active%"]
    rows = []
    for report in reports:
        rows.append(
            [
                report["name"],
                str(report["states"]),
                str(report["end_ms"]),
                _format_phases(report["phases"]),
                str(report["max_abs_mv"]),
                ",".join(str(port) for port in report["active_ports"]) or "-",
                str(report["adi_changes"]),
                f"{report['motor_active_fraction'] * 100:.1f}",
            ]
        )
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    lines = ["  ".join(header.ljust(widths[index]) for index, header in enumerate(headers)).rstrip()]
    lines.append("  ".join("-" * width for width in widths))
    for row in rows:
        lines.append("  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)).rstrip())
    return "\n".join(lines)


def render_markdown(reports: list[dict]) -> str:
    lines = [
        "| run | states | end_ms | phases | max_mv | ports | adi_changes | active% |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for report in reports:
        lines.append(
            f"| {report['name']} | {report['states']} | {report['end_ms']} | {_format_phases(report['phases'])} | "
            f"{report['max_abs_mv']} | {','.join(str(port) for port in report['active_ports']) or '-'} | "
            f"{report['adi_changes']} | {report['motor_active_fraction'] * 100:.1f} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="summarize session command logs")
    parser.add_argument("paths", nargs="*", help="log files or directories (default: sim/.artifacts/runs)")
    parser.add_argument("--pattern", default="*.jsonl")
    parser.add_argument("--workers", type=int, default=None, help="max parallel log readers")
    parser.add_argument("--json", dest="json_out", default=None, help="write JSON report to this path")
    parser.add_argument("--markdown", dest="markdown_out", default=None, help="write Markdown table to this path")
    args = parser.parse_args(argv)
    targets = args.paths or [str(SIM_ROOT / ".artifacts" / "runs")]
    reports = build_report(targets, args.pattern, max_workers=args.workers)
    print(render_table(reports))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")
    if args.markdown_out:
        Path(args.markdown_out).write_text(render_markdown(reports) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

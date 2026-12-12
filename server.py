"""A read-only FastMCP server for a synthetic overnight simulation batch."""
import csv
from pathlib import Path

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

mcp = FastMCP("Simulation triage")
DATA = Path(__file__).with_name("data")


def read_rows(filename: str) -> list[dict]:
    with (DATA / filename).open(newline="") as source:
        return list(csv.DictReader(source))


RUNS = {row["run_id"]: row for row in read_rows("runs.csv")}


def accessible_run(run_id: str) -> dict:
    run = RUNS.get(run_id)
    if run is None or run["team"] != "demo":
        raise ToolError("Run unavailable in the demo workspace.")
    return run


@mcp.tool
def list_failed_runs() -> list[str]:
    """List failed run IDs in the demo team's overnight batch."""
    return [r["run_id"] for r in RUNS.values()
            if r["team"] == "demo" and r["batch"] == "overnight" and r["status"] == "failed"]


@mcp.tool
def get_run_logs(run_id: str) -> list[dict]:
    """Return timestamped events for one simulation. Times are seconds since start."""
    accessible_run(run_id)
    return [{"time_s": float(r["time_s"]), "component": r["component"], "event": r["event"]}
            for r in read_rows("logs.csv") if r["run_id"] == run_id]


@mcp.tool
def get_vehicle_trace(run_id: str) -> list[dict]:
    """Return sampled brake commands from 0 to 1, with time in simulation seconds."""
    accessible_run(run_id)
    return [{"time_s": float(r["time_s"]), "brake_command": float(r["brake_command"])}
            for r in read_rows("traces.csv") if r["run_id"] == run_id]


@mcp.tool
def find_passing_baseline(run_id: str) -> list[dict]:
    """Find a passing previous-batch run with matching scenario, seed, and configuration."""
    run = accessible_run(run_id)
    return [{key: r[key] for key in ("run_id", "scenario", "seed", "config", "build")}
            for r in RUNS.values()
            if r["team"] == run["team"] and r["batch"] == "previous" and r["status"] == "passed"
            and all(r[k] == run[k] for k in ("scenario", "seed", "config"))]


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)

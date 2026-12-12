"""A deterministic MCP client for a live, offline presentation."""
import argparse
import asyncio
import json
import sys
from collections import defaultdict
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


def server_transport():
    return StdioTransport(command=sys.executable, args=[str(Path(__file__).with_name("server.py").resolve())])


async def walkthrough(step: bool):
    def section(title):
        if step:
            input("\nPress Return to continue… ")
        print(f"\n{title}\n{'─' * len(title)}")

    async with Client(server_transport()) as client:
        async def call(tool, **args):
            return (await client.call_tool(tool, args)).data

        section("What can this server do?")
        for tool in await client.list_tools():
            print(f"{tool.name}({', '.join(tool.inputSchema.get('required', []))})")

        section("What did SIM-042 report?")
        print(json.dumps(await call("get_run_logs", run_id="SIM-042"), indent=2))
        section("What if we leave out run_id?")
        result = await client.call_tool("get_run_logs", {}, raise_on_error=False)
        print(result.content[0].text)

        section("Which failures share a symptom?")
        ids = await call("list_failed_runs")
        groups = defaultdict(set)
        for rid in ids:
            for event in await call("get_run_logs", run_id=rid):
                groups[event["component"], event["event"]].add(rid)
        print(f"{len(ids)} failed simulations")
        for (component, event), members in sorted(groups.items(), key=lambda item: -len(item[1])):
            print(f"{len(members)}  {component}: {event}\n   {', '.join(sorted(members))}")

        section("Why open SIM-042 first?")
        baseline, = await call("find_passing_baseline", run_id="SIM-042")
        print("Matched passing run:", json.dumps(baseline))
        for rid in ("SIM-042", baseline["run_id"]):
            print(rid, "logs:", await call("get_run_logs", run_id=rid))
            print(rid, "trace:", await call("get_vehicle_trace", run_id=rid))
        print("At 14.4 s the brake command is 0.35 in SIM-042 and 0 in the passing run.")
        print("Next: check whether the same sequence occurs in another planner failure.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", action="store_true", help="Pause between presentation beats.")
    asyncio.run(walkthrough(parser.parse_args().step))

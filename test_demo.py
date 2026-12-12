import csv
import unittest
from collections import Counter
from pathlib import Path

from fastmcp import Client
from walkthrough import server_transport


class DemoCases(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = await self.enterAsyncContext(Client(server_transport()))

    async def call(self, tool, **args):
        return (await self.client.call_tool(tool, args)).data

    async def test_discovery_and_schema(self):
        tools = {t.name: t for t in await self.client.list_tools()}
        self.assertEqual(set(tools), {"get_run_logs", "get_vehicle_trace",
                                     "find_passing_baseline", "list_failed_runs"})
        schema = tools["get_run_logs"].inputSchema
        self.assertEqual(schema["required"], ["run_id"])
        self.assertEqual(schema["properties"]["run_id"]["type"], "string")

    async def test_overnight_batch_and_failure_groups(self):
        with (Path(__file__).parent / "data/runs.csv").open() as f:
            batch = [r for r in csv.DictReader(f) if r["batch"] == "overnight"]
        ids = await self.call("list_failed_runs")
        self.assertEqual(len(batch), 100)
        self.assertEqual(len(ids), 12)
        self.assertCountEqual(ids, [r["run_id"] for r in batch if r["status"] == "failed"])
        counts = Counter()
        for rid in ids:
            events = await self.call("get_run_logs", run_id=rid)
            counts.update({(e["component"], e["event"]) for e in events})
        self.assertEqual(counts, {("planner", "deadline missed"): 8,
                                  ("localization", "pose unavailable"): 3,
                                  ("perception", "frame missing"): 1})

    async def test_known_run_and_trace(self):
        self.assertEqual(await self.call("get_run_logs", run_id="SIM-042"),
                         [{"time_s": 14.2, "component": "planner", "event": "deadline missed"}])
        trace = await self.call("get_vehicle_trace", run_id="SIM-042")
        self.assertEqual([(s["time_s"], s["brake_command"]) for s in trace],
                         [(14.0, 0), (14.2, 0), (14.4, 0.35)])

    async def test_matched_passing_run(self):
        baseline, = await self.call("find_passing_baseline", run_id="SIM-042")
        self.assertEqual(baseline, {"run_id": "BASE-042", "scenario": "merge-01",
                                   "seed": "42", "config": "standard", "build": "b101"})
        trace = await self.call("get_vehicle_trace", run_id=baseline["run_id"])
        self.assertEqual(trace[-1], {"time_s": 14.4, "brake_command": 0})
        events = await self.call("get_run_logs", run_id=baseline["run_id"])
        self.assertEqual([e["event"] for e in events], ["scenario complete"])

    async def test_no_matching_baseline(self):
        self.assertEqual(await self.call("find_passing_baseline", run_id="SIM-007"), [])

    async def test_missing_argument(self):
        result = await self.client.call_tool("get_run_logs", {}, raise_on_error=False)
        self.assertTrue(result.is_error)
        self.assertIn("run_id", result.content[0].text)

    async def test_unknown_and_out_of_scope_run(self):
        for name in ("get_run_logs", "get_vehicle_trace", "find_passing_baseline"):
            for run_id in ("SIM-999", "PRIVATE-001"):
                with self.subTest(tool=name, run_id=run_id):
                    result = await self.client.call_tool(name, {"run_id": run_id}, raise_on_error=False)
                    self.assertTrue(result.is_error)
                    self.assertIn("Run unavailable in the demo workspace.", result.content[0].text)


if __name__ == "__main__":
    unittest.main()

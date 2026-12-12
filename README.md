# FastMCP for simulation triage

**100 simulations ran overnight. 12 failed. Which run would you open first?**

This project shows how to expose Python functions through a FastMCP server, test a single lookup in MCP Inspector, and reuse it in a Python client that investigates the whole batch. Both clients use the Model Context Protocol (MCP) to discover and call the same four tools.

[Download the 25-minute PowerPoint with speaker notes](presentation/FastMCP-Simulation-Triage.pptx?raw=true) · [Server](server.py) · [Walkthrough](walkthrough.py) · [Synthetic data](data/)

The deck has 10 main slides and two optional slides for questions and a live replay. Open the **Notes** pane in PowerPoint for the script and timing cues. The deck includes screenshots from the running demo, so you can present it offline.

## Quick start

Use Git and Python 3.11. The commands below assume macOS or Linux and access to this private repository. The Python client starts the server automatically as a local subprocess. Once the dependencies are installed, the walkthrough runs offline without an API key.

```bash
git clone https://github.com/SamuelHanono/fastmcp-simulation-triage.git fastmcp-demo
cd fastmcp-demo
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python walkthrough.py --step
```

Press **Return** at each prompt. Omit `--step` to run the entire walkthrough at once. Keep the terminal in the repository root for the commands below.

On Windows, use `py -3.11 -m venv .venv` and replace `.venv/bin/python` with `.venv\Scripts\python.exe`. Use `node_modules\.bin\mcp-inspector.cmd` for the optional Inspector commands.

## What to look for

| Step | Expected result |
| --- | --- |
| Discover the tools | The server lists four tools. Three require a text argument named `run_id`. |
| Look up `SIM-042` | The planner reports a missed deadline 14.2 seconds into the run. |
| Omit `run_id` | FastMCP reports a missing required argument. The walkthrough deliberately triggers this error and continues. |
| Group the failures | Eight runs report a planner deadline miss, three report an unavailable pose, and one reports a missing perception frame. |
| Compare traces | At 14.4 seconds, the brake command is 0.35 in `SIM-042` and 0 in the matched passing run `BASE-042`. |

With equal failure priority, **SIM-042** is a useful starting point. It represents the largest symptom group and has a passing comparison with the same scenario, seed, and configuration. The two runs use different builds, b102 and b101. The sampled values establish when we observed the difference. Investigating its cause would require more evidence.

## How the tools fit together

[server.py](server.py) registers four read-only Python functions with `@mcp.tool`. FastMCP publishes their descriptions and input schemas and validates incoming arguments. [walkthrough.py](walkthrough.py) uses a scripted client over standard input and output. It chooses the calls and counts distinct run IDs by component and event. A repeated warning in one run counts once for that symptom.

| Tool | Example result |
| --- | --- |
| `list_failed_runs()` | The 12 failed IDs in the overnight batch |
| `get_run_logs("SIM-042")` | A timestamped planner event |
| `get_vehicle_trace("SIM-042")` | Brake commands on a 0–1 scale at 14.0, 14.2 and 14.4 seconds |
| `find_passing_baseline("SIM-042")` | A matching previous-batch run, `BASE-042` |

All records are synthetic. [runs.csv](data/runs.csv) contains 100 overnight runs, one passing baseline and one out-of-scope test record. [logs.csv](data/logs.csv) stores component events. [traces.csv](data/traces.csv) stores sampled brake commands. The demo uses a fixed team filter. The walkthrough selects `SIM-042` for its worked example.

## Try the tools in MCP Inspector

For this optional step, install Node.js 22.19 or newer with npm. The lockfile pins MCP Inspector 2.13.0. Install it once and launch the browser client.

```bash
npm ci --ignore-scripts
node_modules/.bin/mcp-inspector .venv/bin/python server.py
```

1. Open the local URL printed in the terminal if the browser does not open automatically.
2. On **Servers**, turn on the connection for the Python server. Select **Tools**.
3. Choose **get_run_logs**, enter `SIM-042` in **run_id**, and select **Execute Tool**.
4. In **Structured Output**, find `time_s` equal to `14.2`. Try `SIM-999` to see the unavailable-run error.
5. Stop Inspector with **Ctrl+C** in the terminal.

To reproduce the same lookup from the command line, run the following from the project root.

```bash
node_modules/.bin/mcp-inspector --cli .venv/bin/python server.py --method tools/list
node_modules/.bin/mcp-inspector --cli .venv/bin/python server.py --method tools/call --tool-name get_run_logs --tool-arg run_id=SIM-042
```

To reproduce the missing-input case, omit `--tool-arg run_id=SIM-042`. The CLI reports a validation error and exits with an error status. The web form disables execution when this field is empty.

To connect another MCP client, choose the **stdio** transport. Set the command to the absolute path of the virtual environment’s Python executable and pass the absolute path of `server.py` as its only argument. Running `.venv/bin/python server.py` directly starts a server that waits for protocol messages on standard input.

## Run the integration tests

```bash
.venv/bin/python -m unittest -v
```

The [seven tests](test_demo.py) exercise the server through MCP. They check discovery and input types, the failure counts, the known log and trace, matched and unmatched baselines, missing arguments, and unavailable runs. Expected error cases can produce server warnings. A successful test run ends with `OK`.

| Additional case | Expected behavior |
| --- | --- |
| `find_passing_baseline("SIM-007")` | Empty list because the data has no matching pass |
| `get_run_logs("PRIVATE-001")` | Same unavailable response as an unknown ID |
| `get_vehicle_trace("BASE-042")` | Zero brake command at all three sample times |

## Further reading

[FastMCP tools](https://gofastmcp.com/docs/servers/tools) · [FastMCP Python client](https://gofastmcp.com/docs/clients/client) · [MCP Inspector](https://modelcontextprotocol.io/docs/tools/inspector)

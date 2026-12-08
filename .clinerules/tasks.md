# VS Code tasks

Work matching a VS Code task — test, run the server, install skills or MCP servers, first-time setup — goes through the task (Terminal → Run Task). Call the task; do not retype its command.

Before calling a build, test, or run task, call `workspace_get_diagnostics` on the `blackbox` MCP server first and fix what it reports (see `.clinerules/diagnostics.md`).

- Test the API with "FastVercel: Test" (pytest).
- Run the server with "FastVercel: Start Server" (uvicorn on port 8000).
- Install skills and MCP servers with "Skills and MCP Servers: Install" (skills from the lockfile, the MCP servers configuration, the code-review-graph index, and the Semble search warm-up).
- Install the MCP configuration with "MCP: Install Servers".
- Set up the whole environment the first time with "Environment: Run all first time recommended tasks".
- Wire Starship into the shell with "Instalar Starship en Bashrc".

Work outside every task goes through the terminal. For task work, reach for the task first.

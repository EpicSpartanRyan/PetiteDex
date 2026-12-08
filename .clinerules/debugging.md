# Debugging

Debug logic errors with the `blackbox` MCP server: it drives the VS Code debugger through DAP, and it also answers what is broken in the code. Reach for it when diagnostics report a logic error, when a test fails, or when the user reports wrong behavior.

- Start a session with `debug_start`, passing the language type and the entry file.
- Set breakpoints with `debug_set_breakpoint` at the suspect lines (add a `condition` to stop only on the failing case) and list them with `debug_list_breakpoints`.
- Inspect state at a pause with `debug_get_variables` and test a hypothesis with `debug_evaluate`.
- Read the call stack with `debug_get_stack_trace`.
- Fix the code from what the debugger shows, then re-check with `workspace_get_diagnostics` and run the failing case again.
- Stop the session with `debug_stop_session` when the investigation ends and remove breakpoints with `debug_remove_breakpoint`.

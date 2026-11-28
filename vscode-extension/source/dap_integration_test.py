
import importlib.util
import tempfile
import threading
import time
from pathlib import Path

here = Path(__file__).parent

spec = importlib.util.spec_from_file_location(
    "novix_dap_integration",
    here / "novix_dap.py"
)

dap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dap)

source = """import novix.stdf
value = 10
value = value + 5
out(value)
"""

with tempfile.TemporaryDirectory() as td:
    program = Path(td) / "integration.nvx"
    program.write_text(source, encoding="utf-8")

    adapter = dap.Adapter()

    events = []
    lock = threading.Lock()

    def capture_event(name, body=None):
        with lock:
            events.append((name, body or {}))

    dap.event = capture_event

    # Load the program and runtime.
    adapter.start(program)

    # Simulate VS Code's configurationDone request.
    adapter.start_execution()

    # Wait for the initial entry pause.
    deadline = time.time() + 5

    while (
        time.time() < deadline
        and not adapter.paused
        and not adapter.terminated
    ):
        time.sleep(0.01)

    assert adapter.paused, "debugger did not pause at entry"

    # Add breakpoint at line 3.
    adapter.breakpoints = {3: None}

    # Continue execution.
    adapter.resume("continue")

    deadline = time.time() + 5

    while (
        time.time() < deadline
        and not (
            adapter.paused
            and adapter.current_line == 3
        )
        and not adapter.terminated
    ):
        time.sleep(0.01)

    assert (
        adapter.paused and adapter.current_line == 3
    ), (
        f"breakpoint not hit: "
        f"paused={adapter.paused}, "
        f"line={adapter.current_line}"
    )

    # Verify variable evaluation.
    scopes = adapter.scope_chain()

    value = adapter.evaluate("value")

    assert value == 10, (
        f"expected value=10 at line 3, got {value}"
    )

    # Continue to completion.
    adapter.resume("continue")
    adapter.thread.join(timeout=5)

    assert adapter.terminated, (
        "debugger did not terminate after continue"
    )

    stopped = [
        body.get("reason")
        for name, body in events
        if name == "stopped"
    ]

    assert "breakpoint" in stopped, (
        f"breakpoint stop event missing: {stopped}"
    )

    print("DAP_INTEGRATION_TEST=PASS")
    print("STOP_REASONS=", stopped)
    print("BREAKPOINT_LINE=", 3)

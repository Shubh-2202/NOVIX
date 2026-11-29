#!/usr/bin/env python3
"""NOVIX Debug Adapter Protocol server (source-level stepping and breakpoints)."""

import importlib.util
import json
import sys
import threading
import traceback
from pathlib import Path


_write_lock = threading.Lock()
_seq = 1


def send(message):
    """Write one Debug Adapter Protocol message to stdout."""
    global _seq
    with _write_lock:
        message.setdefault("seq", _seq)
        _seq += 1
        data = json.dumps(message, separators=(",", ":")).encode("utf-8")
        sys.__stdout__.buffer.write(
            f"Content-Length: {len(data)}\r\n\r\n".encode("ascii")
        )
        sys.__stdout__.buffer.write(data)
        sys.__stdout__.buffer.flush()


def event(name, body=None):
    send({"type": "event", "event": name, "body": body or {}})


def response(req, body=None, success=True, message=None):
    item = {
        "type": "response",
        "request_seq": req.get("seq", 0),
        "command": req.get("command", ""),
        "success": success,
        "body": body or {},
    }
    if message:
        item["message"] = message
    send(item)


class Output:
    """Redirect NOVIX program output to the VS Code Debug Console."""

    def write(self, value):
        if value:
            event("output", {"category": "stdout", "output": str(value)})
        return len(value)

    def flush(self):
        pass


class Adapter:
    def __init__(self):
        self.program = None
        self.runtime = None
        self.breakpoints = {}
        self.thread = None

        self.condition = threading.Condition()
        self.mode = "entry"
        self.paused = False
        self.terminated = False
        self.pause_requested = False

        self.current_line = 1
        self.current_text = ""
        self.current_scope = {}
        self.call_stack = []
        self.step_depth = None

        self.variable_refs = {}
        self.objects = {}
        self.next_ref = 1

        self.exception = None
        self.started = False
        self.configured = False
        self.source_line_count = 0

    # ------------------------------------------------------------------
    # Launch and runtime
    # ------------------------------------------------------------------

    def start(self, program):
        """Load the NOVIX runtime, but do not execute until configurationDone."""
        if not program:
            raise ValueError("No NOVIX program was provided.")

        program_path = Path(program).expanduser().resolve()
        if not program_path.is_file():
            raise FileNotFoundError(f"NOVIX file not found: {program_path}")

        self.program = str(program_path)
        self.source_line_count = len(
            program_path.read_text(encoding="utf-8").splitlines()
        )

        # In a PyInstaller one-file build, bundled data files are extracted
        # under sys._MEIPASS. In source/development mode, use the adjacent file.
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        runtime_path = bundle_root / "novix_debug_runtime.py"
        if not runtime_path.is_file():
            raise FileNotFoundError(
                f"novix_debug_runtime.py was not found beside novix_dap.py: "
                f"{runtime_path}"
            )

        spec = importlib.util.spec_from_file_location(
            "novix_debug_runtime", runtime_path
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load NOVIX runtime: {runtime_path}")

        self.runtime = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.runtime)
        self.runtime.DEBUG_HOOK = self.hook

    def start_execution(self):
        """Start the program once VS Code has sent configurationDone."""
        if self.thread is not None:
            return

        self.configured = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        old_stdout = sys.stdout
        try:
            sys.stdout = Output()
            self.runtime.run_file(self.program)
            event(
                "output",
                {
                    "category": "console",
                    "output": "\n[NOVIX] Program finished.\n",
                },
            )
        except SystemExit as exc:
            event(
                "output",
                {
                    "category": "console",
                    "output": f"\n[NOVIX] {exc}\n",
                },
            )
        except Exception as exc:
            self.exception = exc
            line = getattr(self.runtime, "CURRENT_LINE", None)
            event(
                "output",
                {
                    "category": "stderr",
                    "output": f"\nNOVIX ERROR: {exc}\nAt line: {line}\n",
                },
            )
            event(
                "stopped",
                {
                    "reason": "exception",
                    "threadId": 1,
                    "text": str(exc),
                    "allThreadsStopped": True,
                },
            )
        finally:
            sys.stdout = old_stdout
            with self.condition:
                self.terminated = True
                self.paused = False
                self.condition.notify_all()

            event(
                "exited",
                {"exitCode": 0 if self.exception is None else 1},
            )
            event("terminated", {})

    # ------------------------------------------------------------------
    # Breakpoints and stepping
    # ------------------------------------------------------------------

    def hook(self, line, text, scope, stack):
        if self.terminated:
            return

        try:
            line = int(line or 1)
        except (TypeError, ValueError):
            line = 1

        with self.condition:
            depth = len(stack)
            condition_hit = False

            if line in self.breakpoints:
                expression = self.breakpoints[line]
                if not expression:
                    condition_hit = True
                else:
                    try:
                        previous_variables = self.runtime.VARIABLES
                        self.runtime.VARIABLES = scope
                        try:
                            condition_hit = bool(
                                self.runtime.calculate(expression)
                            )
                        finally:
                            self.runtime.VARIABLES = previous_variables
                    except Exception as exc:
                        event(
                            "output",
                            {
                                "category": "stderr",
                                "output": (
                                    f"NOVIX breakpoint condition error at "
                                    f"line {line}: {exc}\n"
                                ),
                            },
                        )
                        condition_hit = True

            should_stop = (
                self.mode == "entry"
                or condition_hit
                or self.pause_requested
                or (
                    self.mode == "step"
                    and (
                        self.step_depth is None
                        or depth <= self.step_depth
                    )
                )
                or self.mode == "stepIn"
                or (
                    self.mode == "stepOut"
                    and self.step_depth is not None
                    and depth < self.step_depth
                )
            )

            if not should_stop:
                return

            pause_was_requested = self.pause_requested
            was_first_stop = not self.started

            self.mode = "paused"
            self.paused = True
            self.pause_requested = False

            self.current_line = line
            self.current_text = text
            self.current_scope = scope
            self.call_stack = list(stack)

            self.variable_refs = {}
            self.objects = {}
            self.next_ref = 1

            if pause_was_requested:
                reason = "pause"
            elif condition_hit:
                reason = "breakpoint"
            elif was_first_stop:
                reason = "entry"
            else:
                reason = "step"

            self.started = True
            event(
                "stopped",
                {
                    "reason": reason,
                    "threadId": 1,
                    "allThreadsStopped": True,
                },
            )

            while self.paused and not self.terminated:
                self.condition.wait()

    def resume(self, mode):
        with self.condition:
            self.step_depth = len(self.call_stack)
            self.mode = mode
            self.paused = False
            self.condition.notify_all()

    # ------------------------------------------------------------------
    # Variables, scopes, and evaluate
    # ------------------------------------------------------------------

    def display_value(self, value):
        if isinstance(value, str):
            return repr(value), 0, "str"

        if isinstance(value, (int, float, bool, type(None))):
            return repr(value), 0, type(value).__name__

        if isinstance(value, list):
            return f"[{len(value)} items]", self.ref(value), "list"

        if isinstance(value, dict):
            return f"{{{len(value)} items}}", self.ref(value), "dict"

        if hasattr(value, "class_def") and hasattr(value, "properties"):
            class_name = getattr(value.class_def, "name", "Object")
            return f"<{class_name} instance>", self.ref(value.properties), class_name

        if hasattr(value, "name"):
            return (
                f"<{type(value).__name__} {getattr(value, 'name', '')}>",
                0,
                type(value).__name__,
            )

        return f"<{type(value).__name__}>", 0, type(value).__name__

    def variables(self, obj):
        result = []

        if isinstance(obj, list):
            items = [(f"[{index}]", value) for index, value in enumerate(obj)]
        elif isinstance(obj, dict):
            items = list(obj.items())
        elif hasattr(obj, "items"):
            items = list(obj.items())
        else:
            items = []

        for name, value in items:
            if str(name).startswith("__"):
                continue

            display, ref, value_type = self.display_value(value)
            result.append(
                {
                    "name": str(name),
                    "value": display,
                    "type": value_type,
                    "variablesReference": ref,
                }
            )

        return result

    def ref(self, obj):
        key = id(obj)
        if key not in self.variable_refs:
            reference = self.next_ref
            self.next_ref += 1
            self.variable_refs[key] = reference
            self.objects[reference] = obj
        return self.variable_refs[key]

    def scope_chain(self):
        local = self.current_scope
        root = local

        while getattr(root, "parent", None) is not None:
            root = root.parent

        return local, root

    def evaluate(self, expression):
        previous_variables = self.runtime.VARIABLES
        try:
            self.runtime.VARIABLES = self.current_scope
            return self.runtime.calculate(expression)
        finally:
            self.runtime.VARIABLES = previous_variables

    # ------------------------------------------------------------------
    # DAP request handling
    # ------------------------------------------------------------------

    def handle(self, req):
        command = req.get("command")
        args = req.get("arguments") or {}

        if command == "initialize":
            response(
                req,
                {
                    "supportsConfigurationDoneRequest": True,
                    "supportsEvaluateForHovers": True,
                    "supportsConditionalBreakpoints": True,
                    "supportsTerminateRequest": True,
                    "supportsStepBack": False,
                    "supportsFunctionBreakpoints": False,
                    "supportsExceptionInfoRequest": False,
                },
            )
            return

        if command == "launch":
            self.start(args.get("program"))
            response(req, {})
            # VS Code sends setBreakpoints after this event.
            event("initialized", {})
            return

        if command == "setBreakpoints":
            requested = args.get("breakpoints", [])
            self.breakpoints = {}
            verified = []

            for item in requested:
                try:
                    line = int(item.get("line", 0))
                except (TypeError, ValueError):
                    line = 0

                valid = 1 <= line <= self.source_line_count
                if valid:
                    self.breakpoints[line] = item.get("condition") or None

                verified.append(
                    {
                        "verified": valid,
                        "line": line,
                        "message": (
                            None
                            if valid
                            else "Breakpoint line is outside the source file."
                        ),
                    }
                )

            response(req, {"breakpoints": verified})
            return

        if command == "configurationDone":
            response(req, {})
            self.start_execution()
            return

        if command == "threads":
            response(
                req,
                {"threads": [{"id": 1, "name": "NOVIX Main Thread"}]},
            )
            return

        if command == "stackTrace":
            source = {
                "name": Path(self.program).name if self.program else "NOVIX",
                "path": self.program or "",
            }
            stack = list(self.call_stack or [])

            if stack and isinstance(stack[-1], dict):
                frames = [
                    {
                        "id": 1,
                        "name": stack[-1].get("name", "<module>"),
                        "line": self.current_line,
                        "column": 1,
                        "source": source,
                    }
                ]

                for index, caller in enumerate(
                    reversed(stack[:-1]), start=2
                ):
                    frames.append(
                        {
                            "id": index,
                            "name": caller.get("name", "<unknown>"),
                            "line": int(caller.get("line") or 1),
                            "column": 1,
                            "source": source,
                        }
                    )
            else:
                frames = [
                    {
                        "id": 1,
                        "name": stack[-1] if stack else "<module>",
                        "line": self.current_line,
                        "column": 1,
                        "source": source,
                    }
                ]

                for index, name in enumerate(
                    reversed(stack[:-1]), start=2
                ):
                    frames.append(
                        {
                            "id": index,
                            "name": name,
                            "line": self.current_line,
                            "column": 1,
                            "source": source,
                        }
                    )

            response(
                req,
                {"stackFrames": frames, "totalFrames": len(frames)},
            )
            return

        if command == "scopes":
            local, root = self.scope_chain()
            scopes = [
                {
                    "name": "Locals",
                    "variablesReference": self.ref(local),
                    "expensive": False,
                }
            ]

            if root is not local:
                scopes.append(
                    {
                        "name": "Globals",
                        "variablesReference": self.ref(root),
                        "expensive": False,
                    }
                )

            response(req, {"scopes": scopes})
            return

        if command == "variables":
            reference = args.get("variablesReference")
            obj = self.objects.get(reference, self.current_scope)
            response(req, {"variables": self.variables(obj)})
            return

        if command == "continue":
            self.resume("continue")
            response(req, {"allThreadsContinued": True})
            return

        if command == "next":
            self.resume("step")
            response(req, {})
            return

        if command == "stepIn":
            self.resume("stepIn")
            response(req, {})
            return

        if command == "stepOut":
            self.resume("stepOut")
            response(req, {})
            return

        if command == "pause":
            with self.condition:
                self.pause_requested = True
            response(req, {})
            return

        if command == "evaluate":
            expression = args.get("expression", "")
            try:
                value = self.evaluate(expression)
                display, reference, value_type = self.display_value(value)
                response(
                    req,
                    {
                        "result": display,
                        "variablesReference": reference,
                        "type": value_type,
                        "namedVariables": (
                            len(value)
                            if isinstance(value, (dict, list))
                            else 0
                        ),
                    },
                )
            except Exception as exc:
                response(req, {}, False, str(exc))
            return

        if command in ("disconnect", "terminate"):
            with self.condition:
                self.terminated = True
                self.paused = False
                self.condition.notify_all()

            response(req, {})
            if self.thread is None:
                event("terminated", {})
            return

        if command == "exceptionInfo":
            response(
                req,
                {
                    "exceptionId": "NOVIX",
                    "description": "NOVIX runtime exception",
                    "breakMode": "unhandled",
                },
            )
            return

        response(req, {}, False, "Unsupported request: " + str(command))


def read_message(stream):
    headers = {}

    while True:
        line = stream.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break

        key, _, value = line.decode("ascii").partition(":")
        headers[key.lower()] = value.strip()

    length = int(headers.get("content-length", "0"))
    payload = stream.read(length)
    if len(payload) != length:
        return None

    return json.loads(payload.decode("utf-8"))


def main():
    adapter = Adapter()

    while True:
        request_message = read_message(sys.stdin.buffer)
        if request_message is None:
            break

        try:
            adapter.handle(request_message)
        except Exception as exc:
            response(
                request_message,
                {},
                False,
                f"{exc}\n{traceback.format_exc()}",
            )


if __name__ == "__main__":
    main()

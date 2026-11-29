import json
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path


def send_message(stream, payload):
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    stream.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
    stream.flush()


def reader_loop(stream, messages, errors):
    try:
        while True:
            headers = {}
            while True:
                line = stream.readline()
                if not line:
                    return
                if line in (b"\r\n", b"\n"):
                    break
                key, _, value = line.decode("ascii").partition(":")
                headers[key.lower()] = value.strip()
            length = int(headers.get("content-length", "0"))
            body = stream.read(length)
            if len(body) != length:
                return
            messages.put(json.loads(body.decode("utf-8")))
    except Exception as exc:
        errors.put(exc)


def wait_for(messages, predicate, timeout, label):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            message = messages.get(timeout=max(0.05, deadline - time.time()))
        except queue.Empty:
            break
        if predicate(message):
            return message
    raise TimeoutError(f"Timed out waiting for DAP {label}.")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: test_novix_debug_adapter.py <novix-debug.exe> <sample.nvx>")

    adapter = Path(sys.argv[1]).resolve()
    sample = Path(sys.argv[2]).resolve()
    if not adapter.is_file():
        raise SystemExit(f"Debugger executable not found: {adapter}")
    if not sample.is_file():
        raise SystemExit(f"NOVIX smoke program not found: {sample}")

    process = subprocess.Popen(
        [str(adapter)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    messages = queue.Queue()
    errors = queue.Queue()
    reader = threading.Thread(
        target=reader_loop, args=(process.stdout, messages, errors), daemon=True
    )
    reader.start()

    try:
        send_message(process.stdin, {
            "seq": 1, "type": "request", "command": "initialize",
            "arguments": {"adapterID": "novix", "linesStartAt1": True, "columnsStartAt1": True}
        })
        init = wait_for(messages, lambda m: m.get("type") == "response" and m.get("command") == "initialize", 10, "initialize response")
        if not init.get("success"):
            raise RuntimeError(f"Initialize failed: {init}")

        send_message(process.stdin, {
            "seq": 2, "type": "request", "command": "launch",
            "arguments": {"program": str(sample)}
        })
        launch = wait_for(messages, lambda m: m.get("type") == "response" and m.get("command") == "launch", 10, "launch response")
        if not launch.get("success"):
            raise RuntimeError(f"Launch failed: {launch}")
        wait_for(messages, lambda m: m.get("type") == "event" and m.get("event") == "initialized", 10, "initialized event")

        send_message(process.stdin, {
            "seq": 3, "type": "request", "command": "configurationDone", "arguments": {}
        })
        config = wait_for(messages, lambda m: m.get("type") == "response" and m.get("command") == "configurationDone", 10, "configurationDone response")
        if not config.get("success"):
            raise RuntimeError(f"configurationDone failed: {config}")

        # Continue immediately; this also releases the adapter if the entry hook
        # has already paused the NOVIX execution thread.
        send_message(process.stdin, {
            "seq": 4, "type": "request", "command": "continue",
            "arguments": {"threadId": 1}
        })
        cont = wait_for(messages, lambda m: m.get("type") == "response" and m.get("command") == "continue", 10, "continue response")
        if not cont.get("success"):
            raise RuntimeError(f"Continue failed: {cont}")

        observed_output = []
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                message = messages.get(timeout=max(0.05, deadline - time.time()))
            except queue.Empty:
                break
            if message.get("type") == "event" and message.get("event") == "output":
                observed_output.append(message.get("body", {}).get("output", ""))
            if message.get("type") == "event" and message.get("event") == "terminated":
                break
        output = "".join(observed_output)
        if "NOVIX_DEBUG_SMOKE_OK" not in output:
            raise RuntimeError(f"Expected NOVIX program output was not observed. Output: {output!r}")
        print("PASS: bundled debugger initialized, loaded its embedded runtime, launched NOVIX, and captured program output.")
    finally:
        try:
            process.stdin.close()
        except Exception:
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == "__main__":
    main()

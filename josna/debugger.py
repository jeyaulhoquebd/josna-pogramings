"""জোছনার ডিবাগার: ধাপে ধাপে চালানো, ব্রেকপয়েন্টে থামা, চলকের মান দেখা।

জোছনা এডিটর এটা আলাদা প্রক্রিয়ায় চালায়:
    python -m josna.debugger <পোর্ট> <চাবি> ফাইল.jn [আর্গুমেন্ট...]

প্রোগ্রামের ইনপুট/আউটপুট আগের মতোই stdin/stdout এ থাকে। ডিবাগারের কথাবার্তা
চলে আলাদা একটা লোকাল সংযোগে (127.0.0.1), প্রতি লাইনে একটি JSON:

    এডিটর → ডিবাগার:  {"cmd": "breakpoints", "bps": {"<পূর্ণ পথ>": [লাইন, …]}}
                        {"cmd": "continue" | "step" | "next" | "out" | "pause"}
    ডিবাগার → এডিটর:  {"ev": "paused", "reason": "breakpoint"|"step"|"pause"|"exception",
                         "file", "line", "frames": [...], "error"?}

লাইন লেখার আগেই থামে — অর্থাৎ হলুদ লাইনটি এখনও চলেনি, এরপর চলবে।
"""

from __future__ import annotations

import json
import os
import queue
import socket
import sys
import threading

from .tracer import frames_of, is_user_file


class Debugger:
    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.wfile = sock.makefile("w", encoding="utf-8", newline="\n")
        self.commands: queue.Queue = queue.Queue()
        self.breakpoints: dict[str, set] = {}
        self.mode = "continue"
        self.depth = 0
        self.pause_requested = False
        self.lock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()

    # ─── সংযোগ ───
    def send(self, obj: dict) -> None:
        with self.lock:
            try:
                self.wfile.write(json.dumps(obj, ensure_ascii=False) + "\n")
                self.wfile.flush()
            except OSError:
                os._exit(0)  # এডিটর চলে গেছে

    def _reader(self) -> None:
        for raw in self.sock.makefile("r", encoding="utf-8"):
            try:
                cmd = json.loads(raw)
            except ValueError:
                continue
            kind = cmd.get("cmd")
            if kind == "breakpoints":
                self._set_breakpoints(cmd.get("bps") or {})
            elif kind == "pause":
                self.pause_requested = True
            else:
                self.commands.put(cmd)
        os._exit(0)  # সংযোগ বন্ধ মানে এডিটর থামিয়েছে

    def _set_breakpoints(self, bps: dict) -> None:
        self.breakpoints = {os.path.normcase(os.path.abspath(p)): {int(n) for n in lines} for p, lines in bps.items()}

    # ─── থামা আর চালানো ───
    def wait_for_run(self) -> None:
        """শুরুতে এডিটরের ব্রেকপয়েন্ট আর প্রথম চালানোর আদেশের অপেক্ষা।"""
        self.send({"ev": "ready"})
        self._take(self.commands.get())

    def _take(self, cmd: dict) -> None:
        kind = cmd.get("cmd", "continue")
        if kind == "stop":
            os._exit(130)
        self.mode = kind if kind in ("continue", "step", "next", "out") else "continue"

    def _depth(self, frame) -> int:
        n = 0
        while frame is not None:
            if is_user_file(frame.f_code.co_filename):
                n += 1
            frame = frame.f_back
        return n

    def _should_stop(self, frame):
        if self.pause_requested:
            self.pause_requested = False
            return "pause"
        file = os.path.normcase(os.path.abspath(frame.f_code.co_filename))
        if frame.f_lineno in self.breakpoints.get(file, ()):
            return "breakpoint"
        if self.mode == "step":
            return "step"
        if self.mode == "next" and self._depth(frame) <= self.depth:
            return "step"
        if self.mode == "out" and self._depth(frame) < self.depth:
            return "step"
        return None

    def pause(self, frame, reason: str, extra: dict | None = None) -> None:
        msg = {"ev": "paused", "reason": reason, "file": os.path.abspath(frame.f_code.co_filename),
               "line": frame.f_lineno, "frames": frames_of(frame)}
        if extra:
            msg.update(extra)
        try:
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass
        self.send(msg)
        self.depth = self._depth(frame)
        self._take(self.commands.get())

    # ─── sys.settrace ───
    def trace_call(self, frame, event, arg):
        if event == "call" and is_user_file(frame.f_code.co_filename):
            return self.trace_line
        return None

    def trace_line(self, frame, event, arg):
        if event == "line":
            reason = self._should_stop(frame)
            if reason:
                self.pause(frame, reason)
        return self.trace_line


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 3:
        sys.stderr.write("ব্যবহার:  python -m josna.debugger পোর্ট চাবি ফাইল.jn\n")
        return 2
    port, token, path = int(args[0]), args[1], os.path.abspath(args[2])
    if token == "-":
        # এডিটর চাবিটা পরিবেশ চলকে দেয় (কমান্ড লাইন অন্যরা দেখতে পারে)। নিয়ে মুছে ফেলা হয়,
        # যাতে ডিবাগ করা প্রোগ্রাম বা তার চালানো অন্য প্রোগ্রাম এটা না পায়।
        token = os.environ.pop("JOSNA_DEBUG_SECRET", "")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    sock = socket.create_connection(("127.0.0.1", port), timeout=10)
    sock.settimeout(None)
    sock.sendall((json.dumps({"hello": token}) + "\n").encode("utf-8"))
    dbg = Debugger(sock)
    dbg.wait_for_run()

    import builtins

    from .errors import format_error, error_location
    from .runtime import setup
    from .translator import compile_source

    setup()
    with open(path, encoding="utf-8-sig") as fh:
        source = fh.read()
    sys.argv = [path] + args[3:]
    folder = os.path.dirname(path)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    namespace = {"__name__": "__main__", "__file__": path, "__builtins__": builtins}
    code = 0
    try:
        compiled = compile_source(source, path)
        sys.settrace(dbg.trace_call)
        try:
            exec(compiled, namespace)
        finally:
            sys.settrace(None)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 0
    except KeyboardInterrupt:
        code = 130
    except BaseException as e:  # noqa: BLE001
        sys.stderr.write(format_error(e, e.__traceback__))
        sys.stderr.flush()
        tb, last = e.__traceback__, None
        while tb is not None:
            if is_user_file(tb.tb_frame.f_code.co_filename):
                last = tb
            tb = tb.tb_next
        if last is not None:
            loc = error_location(e, e.__traceback__)
            frame = last.tb_frame
            msg = {"ev": "paused", "reason": "exception", "file": os.path.abspath(frame.f_code.co_filename),
                   "line": last.tb_lineno, "frames": frames_of(frame),
                   "error": loc["message"] if loc else str(e)}
            msg["frames"][-1]["line"] = last.tb_lineno
            dbg.send(msg)
            dbg.commands.get()  # ভুলের জায়গায় থেমে থাকো, যতক্ষণ না "চালিয়ে যাও"
        code = 1
    try:
        sys.stdout.flush()
    except Exception:  # noqa: BLE001
        pass
    dbg.send({"ev": "end", "code": code})
    return code


if __name__ == "__main__":
    sys.exit(main())

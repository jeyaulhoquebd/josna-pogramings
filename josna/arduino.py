"""জোছনা → Arduino C++ : ছোট বোর্ডেও (Arduino Uno, Nano, Mega, ESP32) বাংলা কোড, C এর গতিতে।

    josna build আলো.jn --arduino                      arduino/alo/alo.ino বানায়
    josna build আলো.jn --arduino --বোর্ড arduino:avr:uno --পোর্ট COM3
                                                       arduino-cli থাকলে কম্পাইল করে বোর্ডে তোলে

জোছনার একটি ছোট অংশ চলে — যা ছোট বোর্ডে অর্থবহ:
  * সংখ্যা (পূর্ণসংখ্যা/দশমিক), সত্য/মিথ্যা, লেখা; সংখ্যার নির্দিষ্ট তালিকা [১, ২, ৩]
  * যদি / নাহলে যদি / নাহলে, যতক্ষণ, প্রতিটি … মধ্যে পরিসর(…) বা তালিকা, থামো, চালিয়েযাও
  * কাজ (প্যারামিটারের ধরন লিখতে হয়: কাজ জ্বালাও(বার: পূর্ণসংখ্যা))
  * দেখাও() → সিরিয়াল মনিটর;  বোর্ড, সেন্সর, মোটর মডিউল → Arduino এর নিজের কাজ
ফাইলের উপরের কোড একবার চলে (setup); শেষে `যতক্ষণ সত্য:` থাকলে তার ভিতরটা বারবার (loop)।
অভিধান, যেকোনো ধরনের তালিকা, শ্রেণী, পাইথনের লাইব্রেরি — এগুলো বোর্ডে চলে না; থাকলে বাংলায় বলে দেয়।
"""

from __future__ import annotations

import ast
import os
import shutil
import subprocess

from .errors import bn_num
from .transliterate import Names

INDENT = "  "


_KIND_BN = {"Dict": "অভিধান", "DictComp": "অভিধান", "Set": "সেট", "SetComp": "সেট", "ListComp": "তালিকা বানানোর এক-লাইন",
            "Tuple": "টাপল", "Lambda": "লাম্বডা", "ClassDef": "শ্রেণী", "Try": "চেষ্টা/ধরো", "With": "সাথে",
            "Yield": "ফলন", "Await": "অপেক্ষা", "Raise": "তোলো", "Delete": "মুছো", "Match": "মিলাও",
            "GeneratorExp": "জেনারেটর", "Starred": "*", "Slice": "কাটা অংশ [:]", "Attribute": "বৈশিষ্ট্য"}


def _kind(node) -> str:
    name = type(node).__name__
    return _KIND_BN.get(name, name)


class ArduinoError(Exception):
    def __init__(self, node, message):
        self.lineno = getattr(node, "lineno", 0)
        super().__init__(message)


_TYPE_OF_ANN = {"int": "long", "পূর্ণসংখ্যা": "long", "float": "float", "দশমিক": "float",
                "bool": "bool", "বুলিয়ান": "bool", "str": "String", "লেখা": "String"}
_MATH = {"বর্গমূল": "sqrt", "sqrt": "sqrt", "সাইন": "sin", "sin": "sin", "কোসাইন": "cos", "cos": "cos",
         "ট্যান": "tan", "tan": "tan", "লগ": "log", "log": "log", "সূচক": "exp", "exp": "exp",
         "ছাদ": "ceil", "ceil": "ceil", "মেঝে": "floor", "floor": "floor", "ঘাত_দশমিক": "pow", "pow": "pow"}
# বোর্ড/সেন্সর/মোটর এর "বস্তু": (মডিউল, শ্রেণী) → ধরন
_DEVICES = {("বোর্ড", "পিন"): "pin", ("বোর্ড", "এলইডি"): "pin", ("বোর্ড", "এনালগ"): "analog",
            ("বোর্ড", "পিডব্লিউএম"): "pwm", ("সেন্সর", "আলো"): "light", ("সেন্সর", "মাটির_আর্দ্রতা"): "soil",
            ("সেন্সর", "গতি"): "motion", ("সেন্সর", "বোতাম"): "button", ("সেন্সর", "দূরত্ব"): "ultra",
            ("সেন্সর", "তাপমাত্রা_আর্দ্রতা"): "dht", ("মোটর", "সার্ভো"): "servo", ("মোটর", "ডিসি"): "dc"}

HELPERS = {
    "ultra": """float josna_distance_cm(int trig, int echo) {
  digitalWrite(trig, LOW); delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long t = pulseIn(echo, HIGH, 30000);
  return t <= 0 ? -1 : t * 0.0343 / 2;
}""",
}


class _Gen:
    def __init__(self):
        self.names = Names(reserved={"setup", "loop", "main", "delay", "millis", "random", "abs", "min", "max",
                                     "round", "sqrt", "sin", "cos", "tan", "log", "exp", "pow", "int", "long",
                                     "float", "bool", "String", "Serial", "pinMode", "digitalWrite"})
        self.globals: dict = {}          # নাম → ধরন
        self.devices: dict = {}          # নাম → (ধরন, [পিনের এক্সপ্রেশন], c_নাম)
        self.funcs: dict = {}            # নাম → (ফেরতের ধরন, [(প্যারামিটার, ধরন)])
        self.includes: set = set()
        self.helpers: set = set()
        self.setup_lines: list = []
        self.device_setup: list = []
        self.uses_serial = False
        self.modules = {"বোর্ড", "সেন্সর", "মোটর", "গণিত", "এলোমেলো", "time", "math"}
        self.aliases: dict = {}

    # ─────────── সাহায্যকারী ───────────
    def c(self, name: str) -> str:
        return self.names.get(name)

    def err(self, node, msg):
        raise ArduinoError(node, msg)

    def module_of(self, node):
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node.id if node.id in self.modules else None)
        return None

    # ─────────── ধরন বোঝা ───────────
    def type_of(self, node, scope):
        if isinstance(node, ast.Constant):
            v = node.value
            return ("bool" if isinstance(v, bool) else "long" if isinstance(v, int) else "float"
                    if isinstance(v, float) else "String" if isinstance(v, str) else self.err(node, "এই ধরনের মান বোর্ডে চলে না"))
        if isinstance(node, ast.Name):
            t = scope.get(node.id) or self.globals.get(node.id)
            if t is None:
                if node.id in self.devices:
                    return "device"
                self.err(node, f"'{node.id}' এ আগে মান দেওয়া হয়নি")
            return t
        if isinstance(node, ast.List):
            inner = {self.type_of(e, scope) for e in node.elts}
            if not node.elts or not inner <= {"long", "float"}:
                self.err(node, "বোর্ডে শুধু সংখ্যার নির্দিষ্ট তালিকা চলে, যেমন [১, ২, ৩]")
            return "float[]" if "float" in inner else "long[]"
        if isinstance(node, ast.Subscript):
            t = self.type_of(node.value, scope)
            if not t.endswith("[]"):
                self.err(node, "শুধু তালিকায় [সূচক] দেওয়া যায়")
            return t[:-2]
        if isinstance(node, (ast.Compare, ast.BoolOp)) or (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not)):
            return "bool"
        if isinstance(node, ast.UnaryOp):
            return self.type_of(node.operand, scope)
        if isinstance(node, ast.IfExp):
            return self.type_of(node.body, scope)
        if isinstance(node, ast.JoinedStr):
            return "String"
        if isinstance(node, ast.BinOp):
            a, b = self.type_of(node.left, scope), self.type_of(node.right, scope)
            if "String" in (a, b):
                return "String"
            if isinstance(node.op, ast.Div) or "float" in (a, b) or isinstance(node.op, ast.Pow):
                return "float"
            return "long"
        if isinstance(node, ast.Call):
            return self.call_type(node, scope)
        self.err(node, f"{_kind(node)} বোর্ডে চলে না — ছোট বোর্ডে শুধু সংখ্যা, লেখা, সংখ্যার তালিকা আর সরল কাজ চলে")

    def call_type(self, node, scope):
        f = node.func
        if isinstance(f, ast.Name):
            n = f.id
            if n in self.funcs:
                return self.funcs[n][0] or "void"
            if n in ("পূর্ণসংখ্যা", "int", "গোল", "round", "দৈর্ঘ্য", "len"):
                return "long"
            if n in ("দশমিক", "float"):
                return "float"
            if n in ("লেখা", "str"):
                return "String"
            if n in ("পরম", "abs", "সর্বোচ্চ", "max", "সর্বনিম্ন", "min"):
                return "float" if any(self.type_of(a, scope) == "float" for a in node.args) else "long"
            if n in ("দেখাও", "print"):
                return "void"
        if isinstance(f, ast.Attribute):
            mod = self.module_of(f.value)
            if mod in ("গণিত", "math"):
                return "float"
            if mod == "বোর্ড":
                return "long" if f.attr == "মিলিসেকেন্ড" else "void"
            if mod == "এলোমেলো":
                return "long"
            if isinstance(f.value, ast.Name) and f.value.id in self.devices:
                kind = self.devices[f.value.id][0]
                if f.attr in ("মান", "নড়ছে", "চাপা"):
                    return "bool" if f.attr != "মান" else "long"
                if f.attr in ("পড়ো", "কাঁচা"):
                    return "long"
                if f.attr in ("শতাংশ", "ভোল্ট", "সেন্টিমিটার", "তাপমাত্রা", "আর্দ্রতা"):
                    return "float"
                return "void"
        return "void"

    # ─────────── এক্সপ্রেশন ───────────
    def expr(self, node, scope):
        if isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, bool):
                return "true" if v else "false"
            if isinstance(v, str):
                return 'String("' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '")'
            if isinstance(v, float):
                return repr(v)
            return f"{v}L" if abs(v) > 32767 else str(v)
        if isinstance(node, ast.Name):
            if node.id in self.devices:
                return self.devices[node.id][2]
            self.type_of(node, scope)
            return self.c(node.id)
        if isinstance(node, ast.BinOp):
            a, b = self.expr(node.left, scope), self.expr(node.right, scope)
            op = type(node.op)
            if op is ast.Pow:
                return f"pow({a}, {b})"
            if op is ast.FloorDiv:
                return f"((long)floor((float)({a}) / ({b})))"
            if op is ast.Div:
                return f"((float)({a}) / ({b}))"
            if op is ast.Mod:
                ta, tb = self.type_of(node.left, scope), self.type_of(node.right, scope)
                return f"fmod({a}, {b})" if "float" in (ta, tb) else f"({a} % {b})"
            sym = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.BitAnd: "&", ast.BitOr: "|",
                   ast.BitXor: "^", ast.LShift: "<<", ast.RShift: ">>"}.get(op)
            if not sym:
                self.err(node, "এই হিসাব বোর্ডে চলে না")
            if sym == "+" and self.type_of(node, scope) == "String":
                return f"(String({a}) + String({b}))"
            return f"({a} {sym} {b})"
        if isinstance(node, ast.UnaryOp):
            v = self.expr(node.operand, scope)
            return {ast.Not: f"!({v})", ast.USub: f"(-{v})", ast.UAdd: v, ast.Invert: f"(~{v})"}[type(node.op)]
        if isinstance(node, ast.BoolOp):
            sym = " && " if isinstance(node.op, ast.And) else " || "
            return "(" + sym.join(self.expr(v, scope) for v in node.values) + ")"
        if isinstance(node, ast.Compare):
            parts, left = [], node.left
            for op, right in zip(node.ops, node.comparators):
                sym = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}.get(type(op))
                if not sym:
                    self.err(node, "এই তুলনা (মধ্যে / হলো) বোর্ডে চলে না")
                parts.append(f"({self.expr(left, scope)} {sym} {self.expr(right, scope)})")
                left = right
            return "(" + " && ".join(parts) + ")"
        if isinstance(node, ast.IfExp):
            return f"(({self.expr(node.test, scope)}) ? ({self.expr(node.body, scope)}) : ({self.expr(node.orelse, scope)}))"
        if isinstance(node, ast.Subscript):
            self.type_of(node, scope)
            return f"{self.expr(node.value, scope)}[{self.expr(node.slice, scope)}]"
        if isinstance(node, ast.JoinedStr):
            parts = []
            for v in node.values:
                if isinstance(v, ast.Constant):
                    parts.append(self.expr(v, scope))
                else:
                    parts.append(f"String({self.expr(v.value, scope)})")
            return "(" + " + ".join(parts or ['String("")']) + ")"
        if isinstance(node, ast.Call):
            return self.call(node, scope)
        self.err(node, f"{_kind(node)} বোর্ডে চলে না — ছোট বোর্ডে শুধু সংখ্যা, লেখা, সংখ্যার তালিকা আর সরল কাজ চলে")

    def call(self, node, scope):
        f, args = node.func, node.args
        A = [self.expr(a, scope) for a in args]
        kw = {k.arg: k.value for k in node.keywords}
        if isinstance(f, ast.Name):
            n = f.id
            if n in ("দেখাও", "print"):
                self.uses_serial = True
                sep = kw.get("sep")
                sep = sep.value if isinstance(sep, ast.Constant) else " "
                out = []
                for i, a in enumerate(A):
                    if i:
                        out.append(f'Serial.print("{sep}")')
                    out.append(f"Serial.print({a})")
                out.append("Serial.println()")
                return "; ".join(out)
            if n in self.funcs:
                return f"{self.c(n)}({', '.join(A)})"
            simple = {"পরম": "abs", "abs": "abs", "সর্বোচ্চ": "max", "max": "max", "সর্বনিম্ন": "min", "min": "min",
                      "গোল": "lround", "round": "lround"}
            if n in simple:
                if n in ("সর্বোচ্চ", "max", "সর্বনিম্ন", "min") and len(A) != 2:
                    self.err(node, "বোর্ডে সর্বোচ্চ/সর্বনিম্ন এ ঠিক দুটি মান দিন")
                return f"{simple[n]}({', '.join(A)})"
            if n in ("পূর্ণসংখ্যা", "int"):
                return f"((long)({A[0]}))"
            if n in ("দশমিক", "float"):
                return f"((float)({A[0]}))"
            if n in ("লেখা", "str"):
                return f"String({A[0]})"
            if n in ("দৈর্ঘ্য", "len"):
                return f"((long)(sizeof({A[0]}) / sizeof({A[0]}[0])))"
            self.err(node, f"'{n}' কাজটি বোর্ডে নেই (নিজের কাজ হলে আগে সংজ্ঞা দিন)")
        if isinstance(f, ast.Attribute):
            mod = self.module_of(f.value)
            if mod in ("গণিত", "math"):
                if f.attr not in _MATH:
                    self.err(node, f"গণিত.{f.attr} বোর্ডে নেই")
                return f"{_MATH[f.attr]}({', '.join(A)})"
            if mod == "এলোমেলো" and f.attr == "সংখ্যা":
                return f"random({A[0]}, ({A[1]}) + 1)"
            if mod == "বোর্ড":
                if f.attr == "থামো_কিছুক্ষণ":
                    return f"delay((unsigned long)(({A[0]}) * 1000))"
                if f.attr == "মিলিসেকেন্ড":
                    return "((long)millis())"
                self.err(node, f"বোর্ড.{f.attr} এখানে চলে না — বস্তুটি একটি চলকে রাখুন, যেমন আলো = বোর্ড.এলইডি()")
            if isinstance(f.value, ast.Name) and f.value.id in self.devices:
                return self.device_call(node, self.devices[f.value.id], f.attr, A)
        self.err(node, "এই কাজটি বোর্ডে চলে না")

    def device_call(self, node, dev, method, A):
        kind, pins, cname = dev
        p = pins[0] if pins else None
        table = {
            ("pin", "চালু"): f"digitalWrite({p}, HIGH)", ("pin", "বন্ধ"): f"digitalWrite({p}, LOW)",
            ("pin", "উল্টাও"): f"digitalWrite({p}, !digitalRead({p}))",
            ("pin", "লেখো"): f"digitalWrite({p}, ({A[0] if A else 0}) ? HIGH : LOW)",
            ("pin", "মান"): f"((long)digitalRead({p}))",
            ("analog", "পড়ো"): f"((long)analogRead({p}))", ("analog", "ভোল্ট"): f"(analogRead({p}) * 5.0 / 1023)",
            ("pwm", "মাত্রা"): f"analogWrite({p}, (int)(constrain(({A[0] if A else 0}), 0, 100) * 255 / 100))",
            ("light", "শতাংশ"): f"(analogRead({p}) * 100.0 / 1023)", ("light", "কাঁচা"): f"((long)analogRead({p}))",
            ("soil", "শতাংশ"): f"(100.0 - analogRead({p}) * 100.0 / 1023)", ("soil", "কাঁচা"): f"((long)analogRead({p}))",
            ("motion", "নড়ছে"): f"(digitalRead({p}) == HIGH)", ("button", "চাপা"): f"(digitalRead({p}) == LOW)",
            ("ultra", "সেন্টিমিটার"): f"josna_distance_cm({pins[0]}, {pins[1] if len(pins) > 1 else 0})",
            ("dht", "তাপমাত্রা"): f"{cname}.readTemperature()", ("dht", "আর্দ্রতা"): f"{cname}.readHumidity()",
            ("servo", "কোণ"): f"{cname}.write(constrain(({A[0] if A else 0}), 0, 180))",
            ("dc", "সামনে"): f"analogWrite({p}, (int)(({A[0] if A else 100}) * 255 / 100)); analogWrite({pins[-1]}, 0)",
            ("dc", "পিছনে"): f"analogWrite({p}, 0); analogWrite({pins[-1]}, (int)(({A[0] if A else 100}) * 255 / 100))",
            ("dc", "থামাও"): f"analogWrite({p}, 0); analogWrite({pins[-1]}, 0)",
        }
        if (kind, method) not in table:
            self.err(node, f"'.{method}()' এই যন্ত্রে বোর্ডে চলে না")
        return table[(kind, method)]

    # ─────────── যন্ত্র (পিন, সেন্সর, মোটর) বানানো ───────────
    def try_device(self, target, value, scope):
        if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)):
            return False
        mod = self.module_of(value.func.value)
        key = (mod, value.func.attr)
        if key not in _DEVICES:
            return False
        if target in self.devices:
            return True  # আগেই চেনা (প্রথম ধাপে)
        kind = _DEVICES[key]
        cname = self.c(target)
        args = [self.expr(a, scope) for a in value.args]
        kw = {k.arg: self.expr(k.value, scope) for k in value.keywords}
        s = self.device_setup
        if key == ("বোর্ড", "এলইডি"):
            pins = ["LED_BUILTIN"]
        elif kind == "ultra":
            pins = [kw.get("ট্রিগার", args[0] if args else "0"), kw.get("ইকো", args[1] if len(args) > 1 else "0")]
        elif kind == "dc":
            pins = [kw.get("সামনে", args[0] if args else "0"), kw.get("পিছনে", args[1] if len(args) > 1 else "0")]
        else:
            pins = [args[0] if args else "0"]
        pins = ["LED_BUILTIN" if q == 'String("LED")' else q for q in pins]
        if kind == "pin":
            direction = value.args[1].value if len(value.args) > 1 and isinstance(value.args[1], ast.Constant) else "আউটপুট"
            mode = "INPUT" if direction in ("ইনপুট", "ইন", "in") else "OUTPUT"
            s.append(f"pinMode({pins[0]}, {mode});")
        elif kind in ("motion",):
            s.append(f"pinMode({pins[0]}, INPUT);")
        elif kind == "button":
            s.append(f"pinMode({pins[0]}, INPUT_PULLUP);")
        elif kind in ("pwm",):
            s.append(f"pinMode({pins[0]}, OUTPUT);")
        elif kind == "dc":
            s += [f"pinMode({pins[0]}, OUTPUT);", f"pinMode({pins[1]}, OUTPUT);"]
        elif kind == "ultra":
            self.helpers.add("ultra")
            s += [f"pinMode({pins[0]}, OUTPUT);", f"pinMode({pins[1]}, INPUT);"]
        elif kind == "servo":
            self.includes.add("Servo.h")
            s.append(f"{cname}.attach({pins[0]});")
        elif kind == "dht":
            self.includes.add("DHT.h")
            s.append(f"{cname}.begin();")
        self.devices[target] = (kind, pins, cname)
        return True

    def device_decls(self):
        out = []
        for name, (kind, pins, cname) in self.devices.items():
            if kind == "servo":
                out.append(f"Servo {cname};")
            elif kind == "dht":
                out.append(f"DHT {cname}({pins[0]}, DHT22);")
        return out

    # ─────────── বিবৃতি (statement) ───────────
    def collect_types(self, body, scope, glob_names=()):
        """ব্লকের সব চলকের ধরন (প্রথমবার মান দেওয়ার সময় থেকে)।"""
        for st in body:
            for node in ast.walk(st) if not isinstance(st, (ast.FunctionDef,)) else []:
                if isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Name) and t.id not in scope and t.id not in self.devices \
                                and t.id not in glob_names and not self._is_device_value(node.value):
                            scope[t.id] = self.type_of(node.value, scope)
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    ann = node.annotation.id if isinstance(node.annotation, ast.Name) else ""
                    scope.setdefault(node.target.id, _TYPE_OF_ANN.get(ann) or self.type_of(node.value, scope))
                elif isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id not in scope:
                    it = node.iter
                    if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id in ("পরিসর", "range"):
                        scope[node.target.id] = "long"
                    else:
                        t = self.type_of(it, scope)
                        if not t.endswith("[]"):
                            self.err(node, "বোর্ডে লুপ চলে শুধু পরিসর() বা সংখ্যার তালিকার উপর")
                        scope[node.target.id] = t[:-2]
        return scope

    def _is_device_value(self, value):
        return isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute) and \
            (self.module_of(value.func.value), value.func.attr) in _DEVICES

    def block(self, body, scope, depth):
        out = []
        pad = INDENT * depth
        for st in body:
            out += self.stmt(st, scope, depth)
        return out or [pad + ";"]

    def stmt(self, st, scope, depth):
        pad = INDENT * depth
        if isinstance(st, (ast.Import, ast.ImportFrom)):
            for a in st.names:
                if a.asname:
                    self.aliases[a.asname] = a.name
            return []
        if isinstance(st, ast.Pass):
            return []
        if isinstance(st, ast.Expr):
            if isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                return []  # ব্যাখ্যার লেখা
            return [pad + self.expr(st.value, scope) + ";"]
        if isinstance(st, (ast.Assign, ast.AnnAssign)):
            targets = st.targets if isinstance(st, ast.Assign) else [st.target]
            if len(targets) != 1 or not isinstance(targets[0], (ast.Name, ast.Subscript)):
                self.err(st, "বোর্ডে একবারে একটি চলকেই মান দেওয়া যায়")
            t = targets[0]
            if isinstance(t, ast.Name) and self.try_device(t.id, st.value, scope):
                return []
            if st.value is None:
                return []
            if isinstance(st.value, ast.List):
                if isinstance(t, ast.Name):
                    return []  # তালিকা উপরে ঘোষণার সময়েই মান পায়
                self.err(st, "তালিকার ভিতরে তালিকা বোর্ডে চলে না")
            return [f"{pad}{self.expr(t, scope)} = {self.expr(st.value, scope)};"]
        if isinstance(st, ast.AugAssign):
            sym = {ast.Add: "+=", ast.Sub: "-=", ast.Mult: "*=", ast.Div: "/=", ast.Mod: "%="}.get(type(st.op))
            if not sym:
                self.err(st, "এই জমানো (augmented assignment) বোর্ডে চলে না")
            return [f"{pad}{self.expr(st.target, scope)} {sym} {self.expr(st.value, scope)};"]
        if isinstance(st, ast.If):
            out = [f"{pad}if ({self.expr(st.test, scope)}) {{"] + self.block(st.body, scope, depth + 1)
            orelse = st.orelse
            while len(orelse) == 1 and isinstance(orelse[0], ast.If):
                e = orelse[0]
                out += [f"{pad}}} else if ({self.expr(e.test, scope)}) {{"] + self.block(e.body, scope, depth + 1)
                orelse = e.orelse
            if orelse:
                out += [f"{pad}}} else {{"] + self.block(orelse, scope, depth + 1)
            return out + [pad + "}"]
        if isinstance(st, ast.While):
            if st.orelse:
                self.err(st, "যতক্ষণ এর সাথে নাহলে বোর্ডে চলে না")
            return [f"{pad}while ({self.expr(st.test, scope)}) {{"] + self.block(st.body, scope, depth + 1) + [pad + "}"]
        if isinstance(st, ast.For):
            if not isinstance(st.target, ast.Name):
                self.err(st, "বোর্ডে প্রতিটি লুপে একটি চলকই চলে")
            v = self.c(st.target.id)
            it = st.iter
            if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id in ("পরিসর", "range"):
                a = [self.expr(x, scope) for x in it.args]
                start, stop, step = ("0", a[0], "1") if len(a) == 1 else (a[0], a[1], a[2] if len(a) > 2 else "1")
                down = len(it.args) > 2 and isinstance(it.args[2], ast.UnaryOp) and isinstance(it.args[2].op, ast.USub)
                head = f"for ({v} = {start}; {v} {'>' if down else '<'} {stop}; {v} += {step})"
                return [f"{pad}{head} {{"] + self.block(st.body, scope, depth + 1) + [pad + "}"]
            arr = self.expr(it, scope)
            i = self.c("__সূচক_" + st.target.id)
            head = f"for (long {i} = 0; {i} < (long)(sizeof({arr}) / sizeof({arr}[0])); {i}++)"
            return [f"{pad}{head} {{", f"{pad}{INDENT}{v} = {arr}[{i}];"] + self.block(st.body, scope, depth + 1) + [pad + "}"]
        if isinstance(st, ast.Break):
            return [pad + "break;"]
        if isinstance(st, ast.Continue):
            return [pad + "continue;"]
        if isinstance(st, ast.Return):
            return [pad + ("return;" if st.value is None else f"return {self.expr(st.value, scope)};")]
        if isinstance(st, ast.Global):
            return []
        if isinstance(st, ast.FunctionDef):
            self.err(st, "কাজের ভিতরে কাজ বোর্ডে চলে না — কাজটি ফাইলের উপরের স্তরে লিখুন")
        self.err(st, f"{_kind(st)} বোর্ডে চলে না — বড় বোর্ডের (ESP32/Pico) জন্য --micropython ব্যবহার করুন")

    # ─────────── কাজ ───────────
    def signature(self, fn):
        params = []
        for a in fn.args.args:
            ann = a.annotation.id if isinstance(a.annotation, ast.Name) else None
            if ann not in _TYPE_OF_ANN:
                self.err(fn, f"'{fn.name}' কাজের '{a.arg}' এর ধরন লিখুন, যেমন  কাজ {fn.name}({a.arg}: পূর্ণসংখ্যা)")
            params.append((a.arg, _TYPE_OF_ANN[ann]))
        ret = None
        if fn.returns is not None:
            ret = _TYPE_OF_ANN.get(fn.returns.id if isinstance(fn.returns, ast.Name) else "")
        self.funcs[fn.name] = (ret, params)

    def function(self, fn):
        ret, params = self.funcs[fn.name]
        scope = {p: t for p, t in params}
        glob = {n for node in ast.walk(fn) if isinstance(node, ast.Global) for n in node.names}
        if ret is None:
            rets = [n for n in ast.walk(fn) if isinstance(n, ast.Return) and n.value is not None]
            tmp = dict(scope)
            self.collect_types(fn.body, tmp, glob)
            ret = self.type_of(rets[0].value, tmp) if rets else "void"
            self.funcs[fn.name] = (ret, params)
        local = self.collect_types(fn.body, dict(scope), glob)
        decls = [f"{INDENT}{self.decl(n, t, fn.body)}" for n, t in local.items() if n not in scope]
        body = self.block(fn.body, local, 1)
        head = f"{ret} {self.c(fn.name)}({', '.join(f'{t} {self.c(p)}' for p, t in params)})"
        return head, [head + " {"] + decls + body + ["}"]

    def decl(self, name, typ, body=()):
        if typ.endswith("[]"):
            lit = self._list_literal(name, body)
            return f"{typ[:-2]} {self.c(name)}[] = {{{lit}}};"
        init = {"long": "0", "float": "0.0", "bool": "false", "String": '""'}.get(typ, "0")
        return f"{typ} {self.c(name)} = {init};"

    def _list_literal(self, name, body):
        for st in body:
            for node in ast.walk(st):
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.List) and \
                        any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
                    return ", ".join(self.expr(e, {}) for e in node.value.elts)
        return "0"

    # ─────────── পুরো ফাইল ───────────
    def program(self, tree, title):
        funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
        rest = [n for n in tree.body if not isinstance(n, ast.FunctionDef)]
        for n in rest:
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                self.stmt(n, {}, 0)
        loop_body = []
        if rest and isinstance(rest[-1], ast.While) and isinstance(rest[-1].test, ast.Constant) and rest[-1].test.value is True:
            loop_body = rest[-1].body
            rest = rest[:-1]
        # বৈশ্বিক চলকের ধরন: উপরের কোড আর লুপ — কাজগুলোর আগেই, যাতে কাজের ভিতর থেকে দেখা যায়
        for fn in funcs:
            self.signature(fn)
        # যন্ত্রগুলো আগে চিনে রাখা (ধরন বের করার আগে)
        for st in rest:
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                self.try_device(st.targets[0].id, st.value, {})
        self.collect_types(rest + loop_body, self.globals)
        func_code = []
        protos = []
        for fn in funcs:
            head, code = self.function(fn)
            protos.append(head + ";")
            func_code += code + [""]
        setup = self.block(rest, self.globals, 1) if rest else []
        loop = self.block(loop_body, self.globals, 1) if loop_body else [INDENT + ";"]
        lines = [f"// {title} — জোছনা থেকে বানানো Arduino প্রোগ্রাম (josna build --arduino)",
                 "// এই ফাইল বদলাবেন না; মূল .jn ফাইলটি বদলে আবার বানান।", ""]
        lines += [f"#include <{i}>" for i in sorted(self.includes)]
        if self.includes:
            lines.append("")
        lines += self.device_decls()
        lines += [self.decl(n, t, rest + loop_body) for n, t in self.globals.items()]
        lines.append("")
        for h in sorted(self.helpers):
            lines += HELPERS[h].split("\n") + [""]
        lines += protos + ([""] if protos else []) + func_code
        serial = [INDENT + "Serial.begin(9600);"] if self.uses_serial else []
        lines += ["void setup() {"] + serial + [INDENT + x for x in self.device_setup] + [x for x in setup if x.strip() != ";"] + ["}", ""]
        lines += ["void loop() {"] + loop + ["}", ""]
        return "\n".join(lines)


def to_arduino(source: str, filename: str = "<জোছনা>", title: str = "জোছনা") -> str:
    """জোছনা কোড → Arduino C++ (.ino এর লেখা)। না পারলে ArduinoError (লাইন নম্বরসহ)।"""
    from .translator import to_python_tree
    python, tree = to_python_tree(source, filename)
    tree = tree if tree is not None else ast.parse(python, filename)
    return _Gen().program(tree, title)


def build_arduino(main: str, out: str = "arduino", fqbn: str | None = None, port: str | None = None) -> int:
    from .files import display_path, read_source
    from .transliterate import to_ascii
    if not os.path.isfile(main) or not main.endswith(".jn"):
        print("ত্রুটি: একটি .jn ফাইল দিন, যেমন:  josna build আলো.jn --arduino")
        return 2
    stem = os.path.splitext(os.path.basename(main))[0]
    sketch = to_ascii(stem) or "josna_sketch"
    try:
        code = to_arduino(read_source(main), main, stem)
    except ArduinoError as e:
        print(f"বোর্ডের জন্য বানানো গেল না — {display_path(main)}, লাইন {bn_num(e.lineno)}: {e}")
        return 1
    folder = os.path.join(out, sketch)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, sketch + ".ino")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(code)
    print(f"তৈরি হয়েছে: {display_path(path)}")
    cli = shutil.which("arduino-cli")
    if fqbn and cli:
        print("কম্পাইল হচ্ছে…")
        if subprocess.run([cli, "compile", "--fqbn", fqbn, folder]).returncode != 0:
            return 1
        if port:
            print("বোর্ডে তোলা হচ্ছে…")
            return subprocess.run([cli, "upload", "-p", port, "--fqbn", fqbn, folder]).returncode
        return 0
    print("বোর্ডে তুলতে: Arduino IDE দিয়ে ফাইলটি খুলে ⬆ চাপুন, অথবা arduino-cli থাকলে:")
    print(f"    josna build {os.path.basename(main)} --arduino --বোর্ড arduino:avr:uno --পোর্ট COM3")
    if "DHT.h" in code:
        print("DHT সেন্সরের জন্য Arduino IDE এ 'DHT sensor library' (Adafruit) ইনস্টল করুন।")
    return 0

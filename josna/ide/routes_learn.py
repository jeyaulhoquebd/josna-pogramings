"""এডিটরের "কোর্স" অংশের রাস্তা: ধাপে ধাপে কোর্স, আইসিটি অনুশীলন আর ক্লাস।

সব পথ state.inside দিয়ে খোলা ফোল্ডারের ভিতরে আটকানো; ছাত্রের নিজের ফাইল কখনো মুছে লেখা হয় না।
"""

from __future__ import annotations

import functools
import os
import webbrowser
from pathlib import Path

from .. import classroom, course, ict

_made: set = set()  # এই সার্ভারের নিজের বানানো পাতা (সনদ, ফলাফল); শুধু এগুলোই ব্রাউজারে খোলা যায়


def _fail(message: str):
    from .server import ApiError  # দেরিতে আমদানি, নইলে server ↔ routes চক্র হতো
    return ApiError(message)


def _route(fn):
    """কোর্স/ক্লাসের বাংলা ভুল সরাসরি ব্যবহারকারীকে দেখানো হয়।"""
    @functools.wraps(fn)
    def wrapped(state, req):
        try:
            return fn(state, req)
        except (course.CourseError, classroom.ClassError) as e:
            raise _fail(str(e)) from None
    return wrapped


def _str(req: dict, key: str, limit: int = 200, default: str = "") -> str:
    value = req.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str) or len(value) > limit:
        raise _fail(f"'{key}' অংশটি ঠিক নয় বা অনেক বড়।")
    return value


def _int(value) -> int:
    if type(value) is not int or not 0 <= value <= 10000:
        raise _fail("অনুরোধের নম্বরটি ঠিক নয়।")
    return value


def _rel(state, path: str) -> str:
    return os.path.relpath(path, state.root).replace("\\", "/")


def _folder(state, req: dict, key: str = "folder") -> str:
    full = state.inside(_str(req, key, 1000))
    if not os.path.isdir(full):
        raise _fail("ফোল্ডারটি পাওয়া যায়নি।")
    return full


def _create(state, rel: str, text: str) -> dict:
    created = course.create_if_missing(state.inside(rel), text)
    return {"path": rel, "created": created}


def _student_file(state, rel: str) -> str:
    full = state.inside(rel)
    if not os.path.isfile(full):
        raise _fail(f"'{rel}' ফাইলটি নেই। আগে \"কোডটি খুলুন\" চাপুন।")
    return full


# ─────────── কোর্স ───────────
def _step(req: dict) -> dict:
    step = course.find_step(_int(req.get("id")))
    if not step:
        raise _fail("এই নম্বরের কোনো ধাপ নেই।")
    return step


def course_overview(state, req: dict) -> dict:
    return course.overview()


def course_step(state, req: dict) -> dict:
    step = _step(req)
    keys = ("id", "kind", "title", "unit", "unit_title", "text", "code", "input", "question", "task", "hint",
            "solution")
    out = {k: step[k] for k in keys if k in step}
    if step["kind"] == "quiz":
        out["choices"] = [c["text"] for c in step["choices"]]
    done, _ = course.done_ids(course.PROGRESS)
    out.update(done=str(step["id"]) in done, total=len(course.all_steps()))
    return out


def course_read_done(state, req: dict) -> dict:
    step = _step(req)
    warning = course.mark_done(course.PROGRESS, step["id"]) if step["kind"] == "read" else ""
    return {"warning": warning}


def course_answer(state, req: dict) -> dict:
    return course.answer(_step(req), _int(req.get("choice")))


def course_open(state, req: dict) -> dict:
    step = _step(req)
    if step["kind"] == "code":
        return _create(state, course.code_rel(step), course.file_text(step))
    if not step.get("code"):
        raise _fail("এই ধাপে খোলার মতো কোড নেই।")
    out = _create(state, course.example_rel(step), course.file_text(step))
    out["input"] = step.get("input", "")
    return out


def course_check(state, req: dict) -> dict:
    step = _step(req)
    if step["kind"] != "code":
        raise _fail("এটি কোডের ধাপ নয়।")
    return course.check(_student_file(state, course.code_rel(step)), step)


def course_certificate(state, req: dict) -> dict:
    made = course.make_certificate(_str(req, "name", 200), state.inside(course.FOLDER))
    _made.add(os.path.normcase(made["path"]))
    made["path"] = _rel(state, made["path"])
    return made


def open_page(state, req: dict) -> dict:
    full = state.inside(_str(req, "path", 1000), allow_root=False)
    if os.path.normcase(full) not in _made or not os.path.isfile(full):
        raise _fail("ফাইলটি খোলা গেল না। ফাইল তালিকা থেকে নিজে খুলুন।")
    webbrowser.open(Path(full).as_uri())
    return {"ok": True}


# ─────────── আইসিটি ───────────
def _question(req: dict, kind: str | None = None) -> dict:
    q = ict.find(_int(req.get("id")))
    if not q or (kind and q["type"] != kind):
        raise _fail("এই নম্বরের প্রশ্ন নেই।")
    return q


def ict_list(state, req: dict) -> dict:
    return ict.listing()


def ict_question(state, req: dict) -> dict:
    q = _question(req)
    done, _ = course.done_ids(ict.PROGRESS)
    out = ict.public(q)
    out["done"] = str(q["id"]) in done
    if q["type"] == "code":
        out["solution"] = q["solution"]  # "একটি সমাধান দেখুন" চাপলে তবেই পর্দায় আসে
    return out


def ict_answer(state, req: dict) -> dict:
    return ict.answer(_question(req, "mcq"), _int(req.get("choice")))


def ict_open(state, req: dict) -> dict:
    q = _question(req, "code")
    return _create(state, ict.code_rel(q), ict.file_text(q))


def ict_check(state, req: dict) -> dict:
    q = _question(req, "code")
    return ict.check(_student_file(state, ict.code_rel(q)), q)


def ict_mock(state, req: dict) -> dict:
    return {"questions": [ict.public(q) for q in ict.mock(_str(req, "class", 20) or None)]}


def ict_mock_score(state, req: dict) -> dict:
    answers = req.get("answers")
    if not isinstance(answers, dict) or not 1 <= len(answers) <= 50:
        raise _fail("পরীক্ষার উত্তরগুলো ঠিক নয়।")
    return ict.score({k: None if v is None else _int(v) for k, v in answers.items()})


# ─────────── ক্লাস ───────────
def class_scan(state, req: dict) -> dict:
    return classroom.scan(state.root)


def class_sources(state, req: dict) -> dict:
    return classroom.sources()


def class_create(state, req: dict) -> dict:
    picks, own = req.get("picks") or [], req.get("own") or []
    if not isinstance(picks, list) or not isinstance(own, list) or len(picks) + len(own) > classroom.MAX_TASKS:
        raise _fail("একটি কাজের ফাইলে সর্বোচ্চ ২০টি কাজ রাখা যায়।")
    if not all(isinstance(p, list) and len(p) == 2 and isinstance(p[0], str) for p in picks):
        raise _fail("বেছে নেওয়া কাজের তালিকা ঠিক নয়।")
    data = classroom.make_class(_str(req, "title", classroom.MAX_TITLE), _str(req, "class_name", 60),
                                _str(req, "deadline", 60), [(kind, _int(no)) for kind, no in picks], own)
    path = classroom.write_class(data, state.inside("ক্লাস"))
    return {"path": _rel(state, path), "tasks": len(data["tasks"])}


def class_open(state, req: dict) -> dict:
    path = state.inside(_str(req, "path", 1000), allow_root=False)
    made = classroom.open_class(path, _str(req, "name"), _str(req, "roll"), state.root)
    folder = _rel(state, made["folder"])
    return {"folder": folder, "files": [f"{folder}/{f}" for f in made["files"]]}


def class_work(state, req: dict) -> dict:
    return classroom.work_info(_folder(state, req))


def class_selfcheck(state, req: dict) -> dict:
    only = req.get("no")
    return classroom.self_check(_folder(state, req), None if only is None else _int(only))


def class_submit(state, req: dict) -> dict:
    made = classroom.submit(_folder(state, req))
    return {"path": _rel(state, made["path"]), "check": made["check"]}


def _collect(state, req: dict) -> dict:
    return classroom.collect(_folder(state, req))


def class_review(state, req: dict) -> dict:
    """জমাগুলো পড়া; কিছু চালানো হয় না।"""
    data = _collect(state, req)
    subs = [{"file": s["file"], "roll": s["roll"], "name": s["name"], "time": s["time"],
             "tasks": sorted(s["answers"]),
             "flags": [{"no": no, "reasons": f["reasons"], "key": f["key"]} for no, f in sorted(s["flags"].items())]}
            for s in data["subs"]]
    return {"title": data["class"]["title"], "class_name": data["class"]["class_name"],
            "tasks": [t["title"] for t in data["class"]["tasks"]], "subs": subs, "bad": data["bad"],
            "notes": data["notes"], "warning": classroom.WARNING}


def class_source(state, req: dict) -> dict:
    """একটি জমার কোড, শিক্ষকের দেখার জন্য।"""
    folder = _folder(state, req)
    name = _str(req, "file", 300)
    data = _collect(state, req)
    sub = next((s for s in data["subs"] if s["file"] == name), None)
    if not sub:
        raise _fail(f"'{name}' জমাটি '{_rel(state, folder)}' ফোল্ডারে নেই।")
    return {"name": sub["name"], "roll": sub["roll"],
            "answers": [{"no": no, "source": src, "key": sub["flags"].get(no, {}).get("key", ""),
                         "reasons": sub["flags"].get(no, {}).get("reasons", [])}
                        for no, src in sorted(sub["answers"].items())]}


def class_run(state, req: dict) -> dict:
    if req.get("confirm") is not True:
        raise _fail("চালানোর আগে সতর্কতা পড়ে সম্মতি দিন।")
    allow = req.get("allow") or []
    if not isinstance(allow, list) or len(allow) > 4000 or not all(isinstance(k, str) for k in allow):
        raise _fail("অনুমতির তালিকা ঠিক নয়।")
    folder = _folder(state, req)
    report = classroom.grade_all(_collect(state, req), allow)
    made = classroom.write_report(report, folder)
    _made.add(os.path.normcase(made["html"]))
    report.update(csv=_rel(state, made["csv"]), html=_rel(state, made["html"]))
    return report


ROUTES = {name: _route(fn) for name, fn in {
    "course/overview": course_overview, "course/step": course_step, "course/read_done": course_read_done,
    "course/answer": course_answer, "course/open": course_open, "course/check": course_check,
    "course/certificate": course_certificate, "learn/open_page": open_page,
    "ict/list": ict_list, "ict/question": ict_question, "ict/answer": ict_answer, "ict/open": ict_open,
    "ict/check": ict_check, "ict/mock": ict_mock, "ict/mock_score": ict_mock_score,
    "class/scan": class_scan, "class/sources": class_sources, "class/create": class_create,
    "class/open": class_open, "class/work": class_work, "class/selfcheck": class_selfcheck,
    "class/submit": class_submit, "class/review": class_review, "class/source": class_source,
    "class/run": class_run,
}.items()}

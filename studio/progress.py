# -*- coding: utf-8 -*-
"""Live progress for long jobs. Writes <story>/build/status.json (read by `make.py STORY status` and the dashboard)
and prints a short progress line every few percent so logs show it too."""
import json, os, time

STALE_AFTER = 120          # seconds without an update while "running" -> probably stopped


class Progress:
    def __init__(self, build_dir, job, phases):
        """phases = {"audio": .1, "render": .9}: weight of each phase in the overall percent (in order)"""
        os.makedirs(build_dir, exist_ok=True)
        self.path = os.path.join(build_dir, "status.json")
        self.job, self.phases = job, dict(phases)
        tot = sum(self.phases.values()) or 1
        self.offset, acc = {}, 0.0
        for k, w in self.phases.items():
            self.offset[k] = acc / tot
            acc += w
        self.weight = {k: w / tot for k, w in self.phases.items()}
        self.t0 = time.time()
        self._last_print = -1
        self._last_write = 0.0
        self.update(next(iter(self.phases)), 0, 1)

    def _write(self, d):
        step = os.environ.get("REELMAKER_STEP")          # "2/3:Preview" while a chain (make.py STORY all) is running
        if step:
            try:
                frac, label = step.split(":", 1)
                i, n = frac.split("/")
                d.update(step_i=int(i), step_n=int(n), step_label=label)
            except ValueError:
                pass
        d.update(job=self.job, pid=os.getpid(), started=self.t0, updated=time.time(), elapsed=round(time.time() - self.t0, 1))
        tmp = self.path + ".tmp"
        for _ in range(5):                       # Windows: the dashboard may hold the file for a moment
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(d, f)
                os.replace(tmp, self.path)
                return
            except OSError:
                time.sleep(0.05)
        # still locked: skip this progress tick, never stop the render for it

    def update(self, phase, done, total, note=""):
        k = done / max(1, total)
        pct = 100 * (self.offset[phase] + self.weight[phase] * k)
        el = time.time() - self.t0
        eta = el * (100 - pct) / pct if pct > 3 else None
        now = time.time()
        if now - self._last_write > .5 or done >= total:
            self._last_write = now
            self._write(dict(state="running", phase=phase, pct=round(pct, 1), eta=round(eta) if eta else None, note=note))
        step = int(pct // 5)
        if step != self._last_print:
            self._last_print = step
            print("[%s] %3d%%  %s%s%s" % (self.job, pct, phase, ("  " + note) if note else "",
                                          ("  ~%s left" % fmt_secs(eta)) if eta else ""), flush=True)

    def done(self, result=None, note=""):
        self._write(dict(state="done", phase="done", pct=100, eta=0, result=result, note=note))
        print("[%s] 100%%  done%s" % (self.job, ("  " + result) if result else ""), flush=True)

    def stopped(self):
        """the user pressed Stop: not a failure"""
        self._write(dict(state="stopped", phase="stopped", pct=None, eta=None, note="Stopped by you."))

    def failed(self, msg):
        self._write(dict(state="failed", phase="failed", pct=None, eta=None, note=str(msg)[-2000:]))


def fmt_secs(s):
    if s is None:
        return "?"
    s = int(s)
    return "%d s" % s if s < 60 else "%d min %02d s" % (s // 60, s % 60)


def read(build_dir):
    """status dict or None. Adds 'stale': True when a running job stopped updating."""
    p = os.path.join(build_dir, "status.json")
    if not os.path.exists(p):
        return None
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        return None
    d["age"] = round(time.time() - d.get("updated", 0))
    d["stale"] = d.get("state") == "running" and d["age"] > STALE_AFTER
    return d


def describe(d):
    if not d:
        return "nothing has run yet"
    if d["state"] == "running":
        if d["stale"]:
            return "%s: stopped responding at %s%% (no update for %s). It probably crashed or was closed; run it again." % (
                d["job"], d["pct"], fmt_secs(d["age"]))
        return "%s%s: %s%% (%s%s), running %s, about %s left" % (
            ("step %d of %d, " % (d["step_i"], d["step_n"])) if d.get("step_n", 1) > 1 else "", 
            d["job"], int(d["pct"]), d["phase"], (", " + d["note"]) if d.get("note") else "", fmt_secs(d["elapsed"]),
            fmt_secs(d["eta"]) if d.get("eta") else "?")
    if d["state"] == "done":
        return "%s: done in %s%s" % (d["job"], fmt_secs(d["elapsed"]), (" -> " + d["result"]) if d.get("result") else "")
    if d["state"] == "stopped":
        return "%s: stopped by you" % d["job"]
    return "%s: FAILED after %s: %s" % (d["job"], fmt_secs(d["elapsed"]), d.get("note", ""))

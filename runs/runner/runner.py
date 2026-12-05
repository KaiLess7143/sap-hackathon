#!/usr/bin/env python3
"""Central Colab runner (protocol: openspec/RUNS.md). Stdlib only. See runs/runner/README.md."""
import argparse, collections, json, os, queue, re, shutil, signal, subprocess, sys, tempfile, threading, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
REMOTE = Path(__file__).with_name("remote.py")
SESSION = "spicerush-runner"
REPO_SLUG = "KaiLess7143/sap-hackathon"
GPU = {"t4": "T4", "l4": "L4", "a100": "A100"}  # never H100
MIN_GPU_MB, MIN_RAM_MB = 8000, 8000
TERMINAL = {"passed", "failed", "timeout", "unavailable"}
ALLOC_TIMEOUT = 180
RETRIES = collections.Counter()
CHILDREN = set()  # live child processes, killed on SIGTERM
IDLE_STOP = 300
POLL = 30
EET = timezone(timedelta(hours=2))
SECRETS = []  # redacted from every log/status/journal/stdout line
stop_flag = threading.Event()
GIT_LOCK = threading.RLock()  # serializes git and writes to tracked result files
ALLOC_LOCK = threading.Lock()  # colab new shares one local state file
STATE_LOCK = threading.Lock()
CLAIMED = set()  # request ids being run
MAX = {"n": 3, "logged": False}  # max concurrent sessions; lowered when the account refuses one
TL = threading.local()  # TL.tag = session name for journal lines
ONLY = ""  # --only substring filter on request ids
NAME = "colab"  # this runner's name: `runner:` field value and status.md runner line
LOCAL = {}  # session name -> workdir, for the local backend


def redact(s):
    for t in SECRETS:
        if t:
            s = s.replace(t, "***")
    return s


def now():
    return datetime.now(EET).strftime("%H:%M EET")


def say(rid, msg):
    print(redact(f"RUNNER {rid} {msg}"), flush=True)


class Unavailable(RuntimeError):
    pass


class ProbeFailed(RuntimeError):
    pass


class SlotRefused(Unavailable):
    """An extra (parallel) session was refused: the request is fine, the account limit is reached."""


def clean_err(s):
    return "\n".join(l for l in s.splitlines() if "keyring" not in l.lower() and l.strip())


def kill_group(p):
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        p.kill()


def kill_children():
    for p in list(CHILDREN):
        kill_group(p)


def run(cmd, timeout=None, check=False):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    CHILDREN.add(p)
    try:
        o, e = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_group(p)
        p.communicate()
        raise
    finally:
        CHILDREN.discard(p)
    r = subprocess.CompletedProcess(cmd, p.returncode, o, clean_err(e))
    if check and r.returncode:
        raise RuntimeError(redact(f"{cmd[0]} {cmd[1] if len(cmd) > 1 else ''} failed: {r.stderr[-300:]}"))
    return r


def colab(*args, **kw):
    return run(["colab", *args], **kw)


# ---------- git ----------
def git(*args):
    return run(["git", "-C", str(ROOT), *args])


def sync(msg, paths):
    with GIT_LOCK:
        _sync(msg, paths)


def _sync(msg, paths):
    """Commit `paths` and push, with pull --rebase retries. Never forces."""
    git("add", "--", *[str(p) for p in paths])
    if git("diff", "--cached", "--quiet").returncode == 0:
        return
    r = git("commit", "-q", "-m", msg)
    if r.returncode:
        print("RUNNER git commit failed:", redact(r.stderr[-200:]), flush=True)
        return
    for _ in range(5):
        git("pull", "--rebase", "--autostash", "-q")
        if git("push", "-q", "origin", "HEAD:main").returncode == 0:
            return
        time.sleep(3)
    print("RUNNER push failed after retries (will retry on next sync)", flush=True)


# ---------- journal ----------
class Journal:
    def __init__(self):
        self.path = RUNS / "JOURNAL.md"
        self.dirty = False
        self.last_push = time.time()

    def line(self, rid, event, tag=None):
        tag = tag or getattr(TL, "tag", None)
        if tag:
            event = f"[{tag}] {event}"
        with GIT_LOCK:
            if not self.path.exists():
                self.path.write_text("# Run journal\n\nWritten by runs/runner/runner.py. One line per event.\n\n")
            with self.path.open("a") as f:
                f.write(redact(f"{now()} | {rid} | {event}") + "\n")
            self.dirty = True

    def section(self, md):
        with GIT_LOCK, self.path.open("a") as f:
            f.write("\n" + redact(md.rstrip()) + "\n\n")
            self.dirty = True

    def push(self, msg="journal", extra=()):
        if self.dirty or extra:
            sync(f"runs: {msg}", [self.path, *extra])
            self.dirty = False
        self.last_push = time.time()


J = Journal()


# ---------- requests ----------
def parse_request(path):
    d = {"id": path.stem, "commands": [], "collect": []}
    cur = None
    for raw in path.read_text().splitlines():
        if not raw.strip() or raw.lstrip().startswith("#") and not raw.startswith(" "):
            continue
        m = re.match(r"^(\w+):\s*(.*?)\s*(#.*)?$", raw) if not raw.startswith((" ", "-")) else None
        if m:
            k, v = m.group(1), m.group(2)
            if k in ("commands", "collect"):
                cur = k
            else:
                cur, d[k] = None, v
        elif cur and raw.strip().startswith("- "):
            v = raw.strip()[2:].strip()
            if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            d[cur].append(v)
    d.setdefault("commit", "main")
    d["runtime"] = d.get("runtime", "auto").lower()
    d["priority"] = d.get("priority", "normal").lower()
    d["timeout_s"] = parse_dur(d.get("timeout", "30m"))
    return d


def parse_dur(s):
    n = 0
    for v, u in re.findall(r"(\d+)\s*([hms]?)", s):
        n += int(v) * {"h": 3600, "m": 60, "s": 1, "": 60}[u]
    return n or 1800


def status_fields(txt):
    st = re.search(r"^state:\s*(\w+)", txt, re.M)
    rn = re.search(r"^runner:\s*(\S+)", txt, re.M)
    return (st.group(1) if st else None), (rn.group(1) if rn else "colab")  # old statuses came from colab


def claimed_by_other(rid):
    p = RUNS / "results" / rid / "status.md"
    if not p.exists():
        return False
    st, rn = status_fields(p.read_text())
    return st == "running" and rn != NAME


def status_state(rid):
    p = RUNS / "results" / rid / "status.md"
    if p.exists():
        m = re.search(r"^state:\s*(\w+)", p.read_text(), re.M)
        if m:
            return m.group(1)
    return None


def pending():
    with GIT_LOCK:
        git("pull", "--rebase", "--autostash", "-q")
    reqs = []
    for p in sorted((RUNS / "requests").glob("*.md")):
        if status_state(p.stem) in TERMINAL or p.stem in CLAIMED:
            continue
        try:
            reqs.append(parse_request(p))
        except Exception as e:
            say(p.stem, f"unparsable request: {e}")
    def rank(r):  # R0 smoke, then R1, then critical, then normal; oldest first (ids start with a timestamp)
        i = r["id"]
        return ("-r0-" not in i, "-r1-" not in i, "bench" not in i, r["priority"] != "critical", i)
    reqs.sort(key=rank)
    if not (ROOT / "openspec" / "COMPUTE.md").exists():  # hold runtime:auto until COMPUTE.md exists
        reqs = [r for r in reqs if r["runtime"] != "auto"]
    if ONLY:
        reqs = [r for r in reqs if ONLY in r["id"]]
    reqs = [r for r in reqs if r.get("runner", "any").lower() in ("any", NAME.lower())]
    reqs = [r for r in reqs if not claimed_by_other(r["id"])]
    return reqs


def pick_runtime(req):
    rt = req["runtime"]
    if rt in GPU:
        return rt
    if rt != "auto":
        raise ValueError(f"runtime {rt!r} not allowed (GPU t4/l4/a100 only)")
    cf = ROOT / "openspec" / "COMPUTE.md"
    keys = set(re.findall(r"\br\d+\b", req["id"].lower())) | set(req["id"].lower().split("-"))
    if req.get("stage"):  # explicit stage field wins
        keys = {req["stage"].lower()}
    if cf.exists():
        for line in cf.read_text().splitlines():
            low = line.lower()
            hit = {w for w in re.findall(r"[a-z0-9]+", low)} & keys - {"patrick", "kayus", "jerry"}
            m = re.search(r"\b(t4|l4|a100)\b", low)
            if hit and m and line.startswith("|"):
                return m.group(1)
    return "t4"


# ---------- colab session ----------
class Session:
    def __init__(self, k):
        self.k = k
        self.name = f"{SESSION}-{k}"
        self.runtime = None
        self.hw = None
        self.since = 0
        self.cu0 = None
        self.busy = False
        self.allocating = False
        self.idle_since = time.time()

    @property
    def alive(self):
        return self.runtime is not None

    def start(self, runtime, others_live=0):
        self.cu0 = balance()
        self.allocating = True
        try:
            self._alloc(runtime, others_live)
        finally:
            self.allocating = False
        self.runtime, self.since = runtime, time.time()
        self.hw = None
        try:
            for attempt in range(2):
                res = remote(self.name, {"mode": "probe"}, {}, 120)
                if "hw" in res:
                    self.hw = res["hw"]
                    break
                tail = " | ".join(res["lines"][-5:])[-300:]
                if attempt:
                    raise ProbeFailed(f"probe gave no hardware info (exec rc={res['rc']}): {tail}")
                time.sleep(10)
        except Exception:
            self.stop("probe failed")
            raise
        hw = self.hw
        J.line("-", f"session start {runtime} {hw['gpu']} {hw['gpu_mb']}MB vram, {hw['vcpus']} vCPU, {hw['ram_mb']}MB RAM", self.name)
        say("-", f"session {self.name} start {runtime} {hw['gpu']}")
        if hw["gpu_mb"] < MIN_GPU_MB or hw["ram_mb"] < MIN_RAM_MB:
            self.stop("below minimum hardware")
            raise RuntimeError(f"runtime below minimum (GPU {hw['gpu_mb']} MB, RAM {hw['ram_mb']} MB)")

    def _alloc(self, runtime, others_live):
        tries = 1 if others_live else 3  # an extra session is refused once; a lone one may retry
        for attempt in range(tries):
            print(f"RUNNER alloc {GPU[runtime]} {self.name} (timeout {ALLOC_TIMEOUT}s, try {attempt + 1}/{tries})", flush=True)
            try:
                with ALLOC_LOCK:
                    r = colab("new", "-s", self.name, "--gpu", GPU[runtime], timeout=ALLOC_TIMEOUT)
                last = (clean_err(f"{r.stdout}\n{r.stderr}").splitlines() or ["?"])[-1][:300]
                err = f"colab new failed: {last}" if r.returncode else ""
            except subprocess.TimeoutExpired:
                err = f"allocation of {GPU[runtime]} timed out after {ALLOC_TIMEOUT}s (503/no capacity?)"
            if not err:
                return
            colab("stop", "-s", self.name, timeout=60)  # no half-created session
            if others_live:
                raise SlotRefused(err)
            # "precondition failed" is transient right after a restart (an orphan may still count)
            if "precondition" in err.lower() and attempt < tries - 1 and not stop_flag.is_set():
                print("RUNNER alloc precondition failed, retry in 60s", flush=True)
                stop_flag.wait(60)
                continue
            raise Unavailable(err)

    def stop(self, why="done"):
        if not self.alive and not any(self.name in l for l in colab("sessions").stdout.splitlines()):
            return
        colab("stop", "-s", self.name, timeout=120)
        spent = None
        if self.cu0 is not None and (b := balance()) is not None:
            spent = round(self.cu0 - b, 2)  # approximate: includes other sessions running meanwhile
        J.line("-", f"session stop ({why}), {round((time.time() - self.since) / 60, 1)} min, CU spent ~{spent}", self.name)
        say("-", f"session {self.name} stop ({why}) CU ~{spent}")
        self.runtime = None
        J.push("session stop")


class LocalSession(Session):
    """Runs requests on this machine (remote.py as a subprocess) instead of a Colab VM."""
    local = True

    def __init__(self, name, workdir):
        super().__init__(0)
        self.name = name
        LOCAL[name] = str(Path(workdir).resolve())
        Path(LOCAL[name]).mkdir(parents=True, exist_ok=True)

    def start(self, runtime, others_live=0):
        res = remote(self.name, {"mode": "probe"}, {}, 120)
        if "hw" not in res:
            raise ProbeFailed("local probe failed: " + " | ".join(res["lines"][-5:])[-300:])
        self.hw, self.runtime, self.since = res["hw"], "local", time.time()
        hw = self.hw
        J.line("-", f"runner start {hw['gpu']} {hw['gpu_mb']}MB vram, {hw['vcpus']} vCPU, {hw['ram_mb']}MB RAM", self.name)
        say("-", f"runner {self.name} start local {hw['gpu']}")
        if hw["gpu_mb"] < MIN_GPU_MB or hw["ram_mb"] < MIN_RAM_MB:
            self.runtime = None
            raise RuntimeError(f"machine below minimum (GPU {hw['gpu_mb']} MB, RAM {hw['ram_mb']} MB)")

    def stop(self, why="done"):
        if self.alive:
            J.line("-", f"runner stop ({why})", self.name)
            self.runtime = None
            J.push("runner stop")


Session.local = False


def stop_orphans():
    """Startup cleanup: stop every `spicerush-runner*` session and orphan ('[?]') assignments."""
    for l in colab("sessions").stdout.splitlines():
        m = re.match(r"\[([^\]]*)\]\s+(\S+)", l)
        if m and (m.group(1).startswith(SESSION) or m.group(1) == "?"):
            colab("stop", "-s", m.group(1) if m.group(1) != "?" else m.group(2), timeout=120)
            print(f"RUNNER stopped leftover session {m.group(1)} {m.group(2)}", flush=True)


def balance():
    if LOCAL:
        return None
    m = re.search(r"balance:\s*([\d.]+)", colab("usage").stdout)
    return float(m.group(1)) if m else None


def scrub_history():
    """colab logs exec code incl. --env values in its history; blank the tokens there."""
    for h in (Path.home() / ".config/colab-cli/history").glob(f"{SESSION}*.jsonl"):
        s = h.read_text()
        n = redact(s)
        if n != s:
            h.write_text(n)


def remote(sname, spec, env, timeout, on_line=None):
    """Run remote.py on the VM; return parsed events. on_line(raw) sees each non-event line."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(REMOTE.read_text())
    if sname in LOCAL:
        penv = dict(os.environ, RUN_SPEC=json.dumps(spec), RUN_WORKDIR=LOCAL[sname], **env)
        p = subprocess.Popen([sys.executable, "-u", f.name], env=penv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, bufsize=1, start_new_session=True)
    else:
        args = ["colab", "exec", "-s", sname, "-f", f.name, "--timeout", "0", "--env", "RUN_SPEC=" + json.dumps(spec)]
        for k, v in env.items():
            args += ["--env", f"{k}={v}"]
        p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, start_new_session=True)
    CHILDREN.add(p)
    q = queue.Queue()
    threading.Thread(target=lambda: ([q.put(l) for l in p.stdout], q.put(None)), daemon=True).start()
    res = {"events": [], "lines": []}
    t_end = time.time() + timeout + 120
    while True:
        try:
            l = q.get(timeout=5)
        except queue.Empty:
            l = ""
            if stop_flag.is_set() or time.time() > t_end:
                kill_group(p)
                if sname not in LOCAL:
                    colab("restart-kernel", "-s", sname, timeout=120)
                res["aborted"] = "interrupted" if stop_flag.is_set() else "watchdog"
                break
            if on_line:
                on_line(None)
            continue
        if l is None:
            break
        l = l.rstrip("\n")
        if "keyring" in l.lower():
            continue
        i = l.find("##R {")
        e = None
        if i >= 0:
            try:
                e = json.loads(l[i + 4:])
            except ValueError:
                pass
        if e:
            res["events"].append(e)
            res[e["ev"]] = e
            if on_line:
                on_line(e)
        else:
            res["lines"].append(redact(l))
            if on_line:
                on_line(l)
    p.wait()
    CHILDREN.discard(p)
    os.unlink(f.name)
    scrub_history()
    res["rc"] = p.returncode
    return res


# ---------- results ----------
def test_report(lines):
    mods = collections.defaultdict(lambda: collections.Counter())
    for l in lines:
        m = re.search(r"\(([\w.]+?)\.\w+\.\w+\)\s.*\.\.\. (ok|FAIL|ERROR|skipped)", l)  # unittest -v
        if m:
            mods[m.group(1)][{"ok": "passed", "FAIL": "failed", "ERROR": "failed", "skipped": "skipped"}[m.group(2)]] += 1
            continue
        m = re.match(r"^(PASSED|FAILED|ERROR|SKIPPED)\s+([\w/.]+?)\.py::", l) or re.match(r"^([\w/.]+?)\.py::\S+\s+(PASSED|FAILED|ERROR|SKIPPED)", l)
        if m:
            a, b = m.groups()
            st, mod = (a, b) if a.isupper() else (b, a)
            mods[mod.replace("/", ".")][{"PASSED": "passed", "FAILED": "failed", "ERROR": "failed", "SKIPPED": "skipped"}[st]] += 1
    if not mods:
        return ""
    rows = ["| module | passed | failed | skipped |", "|---|---|---|---|"]
    tot = collections.Counter()
    for k in sorted(mods):
        c = mods[k]
        tot.update(c)
        rows.append(f"| {k} | {c['passed']} | {c['failed']} | {c['skipped']} |")
    rows.append(f"| **total** | {tot['passed']} | {tot['failed']} | {tot['skipped']} |")
    return "\n".join(rows)


def write_results(req, state, info, lines, secs, cu, extra=""):
    with GIT_LOCK:
        return _write_results(req, state, info, lines, secs, cu, extra)


def _write_results(req, state, info, lines, secs, cu, extra=""):
    d = RUNS / "results" / req["id"]
    d.mkdir(parents=True, exist_ok=True)
    hw = info.get("hw") or {}
    fm = (f"state: {state}\nrunner: {NAME if state != 'queued' else '-'}\ncommit: {info.get('sha', req['commit'])}\nruntime: {info.get('runtime', req['runtime'])}\n"
          f"gpu: {hw.get('gpu', '?')} ({hw.get('gpu_mb', '?')} MB)\nvcpus: {hw.get('vcpus', '?')}\nram_mb: {hw.get('ram_mb', '?')}\n"
          f"wall_time_s: {secs}\ncu_spent: {cu}\nauthor: {req.get('author', '?')}\nwhy: {req.get('why', '')}\n")
    body = "\n## Commands\n" + "\n".join(f"- `{c}`" for c in req["commands"]) + "\n"
    tr = test_report(lines)
    if tr:
        body += "\n## Test report\n" + tr + "\n"
    if req.get("note"):
        body += f"\n{req['note']}\n"
    body += extra
    (d / "status.md").write_text(redact(f"# {req['id']}\n\n{fm}{body}"))
    log = lines[-500:]
    if state in ("failed", "timeout"):
        idx = max((i for i, l in enumerate(lines) if "Traceback (most recent call last)" in l), default=None)
        if idx is not None and idx < len(lines) - 500:
            log += ["", "===== full traceback (last) ====="] + lines[idx:idx + 300]
    (d / "log.txt").write_text(redact("\n".join(log)) + "\n")
    return d


def download(sname, remote_path, local_path):
    Path(local_path).parent.mkdir(parents=True, exist_ok=True)
    if sname in LOCAL:
        shutil.copy2(remote_path, local_path)
        return True
    r = colab("download", "-s", sname, remote_path, str(local_path), timeout=600)
    return r.returncode == 0


def untar(tgz, dest):
    """Safe extract: only regular files and dirs, no absolute or parent-dir paths, nothing escaping dest."""
    import tarfile
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tgz) as t:
        for m in t.getmembers():
            parts = Path(m.name).parts
            target = (dest / m.name).resolve()
            if (m.name.startswith("/") or "." * 2 in parts or not (m.isfile() or m.isdir())
                    or (target != dest and dest not in target.parents)):
                raise ValueError(f"unsafe tar member {m.name!r}")
        try:
            t.extractall(dest, filter="data")  # Python >= 3.12 (also 3.11.4+)
        except TypeError:
            t.extractall(dest)  # members already validated above


# ---------- claiming ----------
def origin_status(rid):
    r = git("show", f"origin/main:runs/results/{rid}/status.md")
    return r.stdout if r.returncode == 0 else None


def _drop_local_claim(rid):
    path = f"runs/results/{rid}"
    git("reset", "-q", "--mixed", "HEAD~1")
    git("checkout", "-q", "--", path)
    if git("ls-files", "--error-unmatch", f"{path}/status.md").returncode != 0:
        shutil.rmtree(ROOT / path, ignore_errors=True)


def claim(req):
    """Claim a request by pushing state=running with our runner name. False if another runner got it first."""
    rid = req["id"]
    with GIT_LOCK:
        committed = False
        for _ in range(6):
            git("fetch", "-q", "origin", "main")
            other = origin_status(rid)
            if other:
                st, rn = status_fields(other)
                if st in TERMINAL or (st == "running" and rn != NAME):
                    if committed:
                        _drop_local_claim(rid)
                    say(rid, f"already taken ({st} by {rn}), skipping")
                    return False
            if not committed:
                d = write_results(req, "running", {}, [], 0, "?")
                git("add", "--", str(d))
                if git("diff", "--cached", "--quiet").returncode == 0:
                    return True  # our own earlier claim is already on main
                if git("commit", "-q", "-m", f"runs: {rid} claimed by {NAME}").returncode:
                    return False
                committed = True
            if git("push", "-q", "origin", "HEAD:main").returncode == 0:
                return True
            if git("pull", "--rebase", "--autostash", "-q").returncode != 0:
                git("rebase", "--abort")  # add/add conflict: someone else wrote this status
                _drop_local_claim(rid)
                committed = False
        if committed:
            _drop_local_claim(rid)
        return False


def release(req, why):
    """Hand a claimed request back to the queue (state queued)."""
    d = write_results(req, "queued", {}, [], 0, "?", f"\n{why}\n")
    sync(f"runs: {req['id']} released by {NAME}", [d])


# ---------- one run ----------
def execute(req, sess, tokens):
    rid = req["id"]
    t0 = time.time()
    cu0 = balance()
    J.line(rid, f"run start commit={req['commit']} runtime={sess.runtime} timeout={req['timeout_s']}s")
    say(rid, f"running {sess.runtime}")
    info = {"hw": sess.hw, "runtime": sess.runtime}
    d = write_results(req, "running", info, [], 0, "?")
    sync(f"runs: {rid} running", [d, J.path])
    nb = len(list((RUNS / "journal").glob("batch-*"))) + 1 if (RUNS / "journal").exists() else 1
    spec = {"mode": "run", "id": rid, "repo": REPO_SLUG, "commit": req["commit"], "commands": req["commands"],
            "collect": req["collect"], "timeout": req["timeout_s"], "batch_start": nb}
    batches = []

    def on_line(x):
        if time.time() - J.last_push > 300:
            J.line(rid, f"still running ({round((time.time() - t0) / 60)} min)")
            J.push("journal heartbeat")
        if isinstance(x, dict):
            e = x["ev"]
            if e == "cmd":
                J.line(rid, f"cmd {x['i']}: {x['cmd'][:100]}")
            elif e == "cmd_end" and x["rc"] != 0:
                J.line(rid, f"cmd {x['i']} FAILED rc={x['rc']} after {x['secs']}s")
                say(rid, f"cmd {x['i']} failed rc={x['rc']}")
            elif e == "renderer_missing":
                J.line(rid, "renderer missing")
                say(rid, "renderer missing")
            elif e == "batch":
                dest = RUNS / "journal"
                tgz = Path(tempfile.gettempdir()) / f"batch-{x['n']}.tar.gz"
                try:
                    if download(sess.name, x["tar"], tgz):
                        untar(tgz, dest)
                except Exception as ex:
                    J.line(rid, f"batch {x['n']:03d} download/extract failed: {redact(str(ex))[:150]}")
                tgz.unlink(missing_ok=True)
                J.section(x["md"])
                J.line(rid, f"journal batch {x['n']:03d} (games {x['a']}-{x['b']})")
                batches.append(dest / f"batch-{x['n']:03d}")
                say(rid, f"batch {x['n']:03d} rendered")
                J.push(f"journal batch {x['n']:03d}", [dest / f"batch-{x['n']:03d}"])

    env = {"GH_TOKEN": tokens["gh"], "HF_TOKEN": tokens["hf"]}
    res = remote(sess.name, spec, env, req["timeout_s"], on_line)
    lines = res["lines"]
    done = res.get("done", {})
    state = done.get("state", "failed")
    extra = ""
    if res.get("aborted") == "interrupted":
        state = "queued"
        extra = "\nRun interrupted by runner shutdown; will be retried.\n"
    elif res.get("aborted"):
        state, extra = "timeout", "\nRunner watchdog killed the run.\n"
    elif not done and stop_flag.is_set():
        state, extra = "queued", "\nRun interrupted by runner shutdown; will be retried.\n"
    elif not done:
        lines.append(f"[runner] no result event from VM (exec rc={res['rc']})")
        extra = "\nVM script ended without a result (session lost?).\n"
    if done.get("why"):
        extra += f"\n{done['why']}\n"
    if "renderer_missing" in res:
        extra += "\nNote: renderer missing (runs.journal.render not found).\n"
    if done.get("games"):
        extra += f"\nGame records: {done['games']}\n"
    d = RUNS / "results" / rid
    d.mkdir(parents=True, exist_ok=True)
    if done.get("tar"):
        tgz = Path(tempfile.gettempdir()) / f"{rid}.tar.gz"
        try:
            if not download(sess.name, done["tar"], tgz):
                raise RuntimeError("download failed")
            untar(tgz, d / "collected")
            extra += "\nCollected files: `collected/`\n"
        except Exception as ex:
            extra += f"\ncollect: failed ({type(ex).__name__}: {redact(str(ex))[:200]})\n"
            J.line(rid, f"collect failed: {redact(str(ex))[:150]}")
        tgz.unlink(missing_ok=True)
    if done.get("kept"):
        extra += f"\nLarge files kept on runner {NAME} (no HF token):\n" + "".join(f"- {h}\n" for h in done["kept"])
    if done.get("hf"):
        extra += "\nLarge files on HF `UPBee/spicerush-moe`:\n" + "".join(f"- {h}\n" for h in done["hf"])
    secs = round(time.time() - t0)
    cu1 = balance()
    cu = round(cu0 - cu1, 2) if cu0 is not None and cu1 is not None else "?"
    if "hf_failed" in res:
        extra += "\nHF upload FAILED.\n"
    info["sha"] = res.get("commit", {}).get("sha", req["commit"])
    d = write_results(req, state, info, lines, secs, cu, extra)
    J.line(rid, f"run end {state} in {secs}s, CU {cu}")
    say(rid, f"{state} {secs // 60}m{secs % 60:02d}s {sess.runtime} {sess.name}")
    sync(f"runs: {rid} {state}", [d, J.path, *(RUNS / "journal").glob("batch-*")])
    J.dirty = False


def tokens():
    try:
        gh = run(["gh", "auth", "token"]).stdout.strip()
    except FileNotFoundError:
        gh = os.environ.get("GH_TOKEN", "")
    hfp = Path.home() / ".cache/huggingface/token"
    hf = os.environ.get("HF_TOKEN") or (hfp.read_text().strip() if hfp.exists() else "")
    SECRETS[:] = [gh, hf]
    return {"gh": gh, "hf": hf}


# ---------- workers and main loop ----------
def live_others(sess, slots):
    return sum(1 for s in slots.values() if s is not sess and (s.alive or s.allocating))


def worker(sess, slots, req, tok):
    TL.tag = sess.name
    try:
        if not claim(req):
            return
        try:
            rt = "local" if sess.local else pick_runtime(req)
            if sess.alive and sess.runtime != rt:
                sess.stop("runtime change")
            if not sess.alive:
                try:
                    sess.start(rt, live_others(sess, slots))
                except SlotRefused:
                    raise
                except Unavailable as e:
                    if sess.local or rt == "t4" or "bench" in req["id"] or stop_flag.is_set():
                        raise
                    req["note"] = f"Requested {rt} unavailable ({e}); fell back to t4."
                    J.line(req["id"], req["note"])
                    say(req["id"], f"{rt} unavailable, falling back to t4")
                    sess.start("t4", live_others(sess, slots))
            execute(req, sess, tok)
        except SlotRefused as e:
            n = live_others(sess, slots)
            MAX["n"] = max(1, min(MAX["n"], n))
            if not MAX["logged"]:
                MAX["logged"] = True
                J.line("-", f"max sessions = {MAX['n']} ({e})")
                print(f"RUNNER max sessions = {MAX['n']} ({redact(str(e))[:120]})", flush=True)
            say(req["id"], f"extra session refused, request stays queued")
            release(req, "Extra session refused; requeued.")
        except Exception as e:
            if stop_flag.is_set():
                return
            msg = redact(f"{type(e).__name__}: {e}")
            if isinstance(e, ProbeFailed) and RETRIES[req["id"]] < 1:
                RETRIES[req["id"]] += 1
                release(req, "Probe failed; requeued once.")
                J.line(req["id"], f"probe failed, requeued once: {msg[:150]}")
                say(req["id"], "probe failed, requeued")
                return
            state = "unavailable" if isinstance(e, Unavailable) else "failed"
            say(req["id"], f"{state}: {msg}")
            J.line(req["id"], f"{state} before run: {msg}")
            d = write_results(req, state, {}, [msg], 0, "?", f"\nRunner error: {msg}\n")
            sync(f"runs: {req['id']} {state}", [d, J.path])
    finally:
        with STATE_LOCK:
            CLAIMED.discard(req["id"])
        sess.idle_since = time.time()
        sess.busy = False


def assign(q, slots, tok, threads):
    """Give queued requests (priority order) to free slots: reuse a matching live session first."""
    for req in q:
        try:
            rt = pick_runtime(req)
        except ValueError:
            rt = None
        free = [s for k, s in sorted(slots.items()) if k < MAX["n"] and not s.busy]
        if not free:
            return
        pick = next((s for s in free if s.alive and s.runtime == rt), None) or next((s for s in free if not s.alive), None) or free[0]
        with STATE_LOCK:
            if req["id"] in CLAIMED:
                continue
            CLAIMED.add(req["id"])
        pick.busy = True
        t = threading.Thread(target=worker, args=(pick, slots, req, tok), daemon=True)
        threads.append(t)
        t.start()
        time.sleep(2)  # stagger colab state-file access


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="drain the queue, then exit")
    ap.add_argument("--only", default="", help="only run requests whose id contains this")
    ap.add_argument("--max-sessions", type=int, default=3, help="concurrent Colab sessions (lowered if the account refuses one)")
    ap.add_argument("--backend", choices=["colab", "local"], default="colab")
    ap.add_argument("--name", default="jerry-gpu", help="runner name for --backend local")
    ap.add_argument("--workdir", default="", help="scratch dir for --backend local (clone, outputs)")
    a = ap.parse_args()
    global ONLY, NAME
    ONLY = a.only
    tok = tokens()
    if a.backend == "local":
        if not a.workdir:
            ap.error("--workdir is required with --backend local")
        NAME, MAX["n"] = a.name, 1
        slots = {0: LocalSession(a.name, a.workdir)}
    else:
        MAX["n"] = max(1, a.max_sessions)
        slots = {k: Session(k) for k in range(MAX["n"])}
        stop_orphans()

    def on_signal(*_):
        stop_flag.set()
        kill_children()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    last_idle = 0
    threads = []
    try:
        while not stop_flag.is_set():
            threads[:] = [t for t in threads if t.is_alive()]
            q = pending()
            if q:
                assign(q, slots, tok, threads)
            busy = [s for s in slots.values() if s.busy]
            if not q and not busy:
                if a.once:
                    break
                if time.time() - last_idle > 600:
                    print("RUNNER idle", flush=True)
                    last_idle = time.time()
            for s in slots.values():
                if s.alive and not s.local and not s.busy and time.time() - s.idle_since > IDLE_STOP:
                    s.stop("idle")
            stop_flag.wait(POLL if not busy else 10)
    finally:
        for t in threads:
            t.join(timeout=60)
        for s in slots.values():
            s.stop("exit")
        J.push("journal")


if __name__ == "__main__":
    main()

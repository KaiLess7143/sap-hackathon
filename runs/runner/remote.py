# Runs on the Colab VM (sent with `colab exec -f`). Spec arrives in env RUN_SPEC (JSON);
# GH_TOKEN / HF_TOKEN arrive as env vars. Protocol: lines starting "##R " are JSON events
# for the local runner; everything else is plain output.
import base64, glob, hashlib, json, os, signal, subprocess, sys, tarfile, threading, time

spec = json.loads(os.environ["RUN_SPEC"])
GH = os.environ.pop("GH_TOKEN", "")
HF = os.environ.get("HF_TOKEN", "")
WORK = os.environ.get("RUN_WORKDIR", "/content")  # /content on Colab; the local backend sets it
REPO = WORK + "/repo"
OUT = WORK + "/out"
os.makedirs(OUT, exist_ok=True)
# make `python` resolve on machines that only have python3
os.makedirs(WORK + "/bin", exist_ok=True)
if not os.path.exists(WORK + "/bin/python"):
    os.symlink(sys.executable, WORK + "/bin/python")
os.environ["PATH"] = WORK + "/bin:" + os.environ["PATH"]


def ev(**kw):
    print("##R " + json.dumps(kw), flush=True)


def sh(cmd, timeout=None, cwd=None, env=None, quiet=False):
    """Run a shell command, stream output, kill the process group on timeout. Returns rc (124 = timeout)."""
    p = subprocess.Popen(["bash", "-lc", cmd], cwd=cwd, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, bufsize=1, start_new_session=True)
    timed_out = []

    def kill():
        timed_out.append(1)
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    t = threading.Timer(timeout, kill) if timeout else None
    if t:
        t.start()
    for line in p.stdout:
        if not quiet:
            print(line.rstrip("\n"), flush=True)
    p.wait()
    if t:
        t.cancel()
    return 124 if timed_out else p.returncode


def out(cmd):
    r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
    return r.stdout.strip()


deadline = time.time() + spec.get("timeout", 1800)
left = lambda: max(1, deadline - time.time())

if spec["mode"] == "probe":
    gpu = out("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits").split("\n")[0]
    name, _, mem = gpu.rpartition(",")
    ram = int(out("awk '/MemTotal/{print $2}' /proc/meminfo") or 0) // 1024
    ev(ev="hw", gpu=name.strip(), gpu_mb=int(mem or 0), ram_mb=ram, vcpus=int(out("nproc") or 0))
    raise SystemExit(0)

rid = spec["id"]
state = "passed"
auth = base64.b64encode(f"x-access-token:{GH}".encode()).decode()
git = f'git -c "http.https://github.com/.extraheader=AUTHORIZATION: basic {auth}"' if GH else "git"
url = f"https://github.com/{spec['repo']}.git"
ref = spec["commit"]
rc = 0
if not os.path.isdir(REPO + "/.git"):
    rc = sh(f"{git} clone --no-checkout {url} {REPO}", timeout=left())
if rc == 0:
    rc = sh(f"cd {REPO} && {git} fetch -q origin '+refs/heads/*:refs/remotes/origin/*'", timeout=left())
if rc == 0:
    target = "origin/main" if ref == "main" else ref
    rc = sh(f"cd {REPO} && (git checkout -q -f --detach {target} || ({git} fetch -q origin {ref} && git checkout -q -f --detach {ref})) && git clean -fdq", timeout=left())
if rc != 0:
    ev(ev="done", state="failed", rc=rc, why="git checkout failed")
    raise SystemExit(0)
ev(ev="commit", sha=out(f"cd {REPO} && git rev-parse HEAD"))

req = f"{REPO}/bot/training/requirements.txt"
if os.path.exists(req):
    h = hashlib.sha256(open(req, "rb").read()).hexdigest()[:16]
    mark = f"{WORK}/.req_{h}"
    if os.path.exists(mark):
        print("requirements unchanged: skip pip install")
    else:
        rc = sh(f"{sys.executable} -m pip install -q -r {req}", timeout=left())
        if rc == 0:
            open(mark, "w").close()
        else:
            ev(ev="done", state="failed", rc=rc, why="pip install failed")
            raise SystemExit(0)

# background game-record renderer: every 20 new games -> one journal batch
stop = threading.Event()
bstate = {"n": spec.get("batch_start", 1), "done": 0, "missing": False}
gdir = f"{REPO}/games/{rid}"


def render_batches(final=False):
    while not bstate["missing"]:
        total = len(glob.glob(gdir + "/*.json"))
        if total - bstate["done"] < 20:
            return
        a, b = bstate["done"] + 1, bstate["done"] + 20
        n = bstate["n"]
        od = f"{OUT}/journal/batch-{n:03d}"
        os.makedirs(od, exist_ok=True)
        r = subprocess.run(["nice", "-n", "19", sys.executable, "-m", "runs.journal.render", "--games", gdir, "--out", od, "--batch", str(n)],
                           cwd=REPO, capture_output=True, text=True)
        if r.returncode != 0:
            if "No module named" in r.stderr and "render" in r.stderr:
                bstate["missing"] = True
                ev(ev="renderer_missing")
            else:
                ev(ev="render_failed", err=r.stderr[-600:])
                bstate["missing"] = True
            return
        mds = sorted(glob.glob(od + "/*.md"))
        md = open(mds[0]).read() if mds else f"## Batch {n} (games {a}-{b})\n"
        tar = f"{OUT}/batch-{n:03d}.tar.gz"
        with tarfile.open(tar, "w:gz") as tf:
            tf.add(od, arcname=f"batch-{n:03d}")
        ev(ev="batch", n=n, a=a, b=b, tar=tar, md=md)
        bstate["done"] += 20
        bstate["n"] += 1


def watcher():
    while not stop.wait(10):
        try:
            render_batches()
        except Exception as e:
            ev(ev="render_failed", err=repr(e))
            return


w = threading.Thread(target=watcher, daemon=True)
w.start()

cenv = dict(os.environ)  # GH_TOKEN already popped; HF_TOKEN stays for checkpoint pulls
cenv["RUN_ID"] = rid
cenv["PYTHONUNBUFFERED"] = "1"
for i, c in enumerate(spec["commands"]):
    ev(ev="cmd", i=i, cmd=c)
    t0 = time.time()
    rc = sh(c, timeout=left(), cwd=REPO, env=cenv)
    ev(ev="cmd_end", i=i, rc=rc, secs=round(time.time() - t0, 1))
    if rc != 0:
        state = "timeout" if rc == 124 else "failed"
        break

stop.set()
w.join(timeout=15)
try:
    render_batches()
except Exception as e:
    ev(ev="render_failed", err=repr(e))

# collect: files > 5 MB -> HF, the rest -> one tarball
big, small = [], []
for p in spec.get("collect", []):
    full = os.path.join(REPO, p)
    files = [full] if os.path.isfile(full) else [os.path.join(d, f) for d, _, fs in os.walk(full) for f in fs]
    for f in files:
        (big if os.path.getsize(f) > 5_000_000 else small).append(f)
hf_links, kept = [], []
if big and not HF:
    kept = big  # no HF token: leave the files where they are
elif big:
    try:
        try:
            from huggingface_hub import HfApi
        except ImportError:
            sh(f"{sys.executable} -m pip install -q huggingface_hub")
            from huggingface_hub import HfApi
        api = HfApi(token=HF)
        for f in big:
            rel = os.path.relpath(f, REPO)
            api.upload_file(path_or_fileobj=f, path_in_repo=f"runs/{rid}/{rel}", repo_id="UPBee/spicerush-moe")
            hf_links.append(f"runs/{rid}/{rel}")
    except Exception as e:
        print("HF upload failed:", type(e).__name__)
        ev(ev="hf_failed", err=type(e).__name__)
tar = ""
if small:
    tar = f"{OUT}/{rid}.tar.gz"
    with tarfile.open(tar, "w:gz") as tf:
        for f in small:
            tf.add(f, arcname=os.path.relpath(f, REPO))
ev(ev="done", state=state, rc=rc, tar=tar, hf=hf_links, kept=kept, games=len(glob.glob(gdir + "/*.json")))

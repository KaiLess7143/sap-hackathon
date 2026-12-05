import glob, re, subprocess, sys, time, os
total = time.perf_counter()
for path in sorted(glob.glob("bot/training/tests/test_*.py")):
    module = path[:-3].replace("/", ".")
    start = time.perf_counter()
    try:
        p = subprocess.run([sys.executable, "-m", "unittest", "--durations", "3", module], capture_output=True, text=True,
                           timeout=240, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "HF_HUB_OFFLINE": "1"})
        out = p.stderr
        ran = re.findall(r"Ran (\d+) test", out)
        end = out.strip().splitlines()[-1]
    except subprocess.TimeoutExpired:
        out, ran, end = "", [], "TIMEOUT 240s"
    print(f"{module.split('.')[-1]:24} {time.perf_counter() - start:7.1f} s  tests={ran[-1] if ran else '?'}  {end}", flush=True)
    open(f"{os.path.dirname(__file__)}/{module.split('.')[-1]}.log", "w").write(out)
print(f"total {time.perf_counter() - total:.1f} s")

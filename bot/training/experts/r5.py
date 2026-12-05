"""Round-5 stage driver for the 13 kept strategy experts (openspec/changes/train-strategy-experts).

    python -m bot.training.experts.r5 <datagen|bc|ppo|eval|publish|summary> --experts a,b,c
        [--games 200 --seed-base 0 --workers N --max-minutes M --updates N --eval-games 50 --force]

Every stage is resumable and idempotent: work present under $R5_DIR (default ./r5_work) or on HF is skipped.
Env: HF_TOKEN (HF access), RUN_ID (game records go to games/$RUN_ID), R5_DIR.
Local layout: data/<e>/shard_*, bc/<e>/{bc.pt,metrics.json}, ppo/<e>/{ppo_last.pt,ppo_best.pt,state.json,metrics.json},
eval/<e>.json, publish/<e>/{expert.pt,MODEL_CARD.md}.
Seeds: training 20000 + 1000*index + seed_base (+0..games-1); eval 40000 + 100*index (+0..eval_games-1).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KEPT = ["two_store", "bargain_hunter", "queue_jumper", "sniper", "value", "bigzone_fighter", "rival_reader",
        "monopoly_hunter", "adaptive_snipe", "margin_shield", "secure_first", "cash_fortress", "lean_jit"]
HELD_OUT_STYLES = ("style_switcher", "zone_portfolio", "fast_adaptive")
EXCLUDED_SEEDS = ((5000, 5050), (10000, 10050))  # [start, stop)
HF_REPO = "UPBee/spicerush-moe"
HF_INTERMEDIATE = "r5/"
HF_FINAL = "experts/"
TRAIN_BASE, TRAIN_STRIDE = 20000, 1000
EVAL_BASE, EVAL_STRIDE = 40000, 100
STAGES = ("datagen", "bc", "ppo", "eval", "publish", "summary")


def work_dir() -> Path:
    return Path(os.environ.get("R5_DIR", "r5_work"))


def _check_expert(name: str) -> int:
    if name not in KEPT:
        raise SystemExit(f"unknown expert {name!r}; kept experts: {KEPT}")
    return KEPT.index(name)


def _clash(lo: int, hi: int) -> bool:
    return any(lo < b and a < hi for a, b in EXCLUDED_SEEDS)


def train_seeds(name: str, games: int, seed_base: int = 0) -> tuple[int, int]:
    """[start, stop) of the datagen seeds; disjoint per expert and from EXCLUDED_SEEDS."""
    i = _check_expert(name)
    lo = TRAIN_BASE + TRAIN_STRIDE * i + seed_base
    hi = lo + games
    if seed_base < 0 or games < 1 or seed_base + games > TRAIN_STRIDE or _clash(lo, hi):
        raise SystemExit(f"{name}: seeds {lo}:{hi} leave the expert's {TRAIN_STRIDE}-seed slot or hit an excluded range")
    return lo, hi


def eval_seeds(name: str, games: int) -> tuple[int, int]:
    i = _check_expert(name)
    lo = EVAL_BASE + EVAL_STRIDE * i
    hi = lo + games
    if not 1 <= games <= EVAL_STRIDE or _clash(lo, hi):
        raise SystemExit(f"{name}: eval seeds {lo}:{hi} invalid")
    return lo, hi


# ----- HF helpers (mocked in tests) --------------------------------------------------------------
def _api():
    from huggingface_hub import HfApi
    return HfApi(token=os.environ["HF_TOKEN"])


def hf_list(prefix: str) -> list[str]:
    """Repo files under `prefix` (empty list when none)."""
    return [f for f in _api().list_repo_files(HF_REPO) if f.startswith(prefix)]


def hf_upload_dir(local: Path, path_in_repo: str) -> None:
    _api().upload_folder(folder_path=str(local), path_in_repo=path_in_repo, repo_id=HF_REPO)


def hf_upload_file(local: Path, path_in_repo: str) -> None:
    _api().upload_file(path_or_fileobj=str(local), path_in_repo=path_in_repo, repo_id=HF_REPO)


def hf_download_dir(prefix: str, dest: Path) -> bool:
    """Copies repo dir `prefix` into `dest`; False when the repo has nothing there."""
    if not hf_list(prefix.rstrip("/") + "/"):
        return False
    from huggingface_hub import snapshot_download
    with tempfile.TemporaryDirectory() as tmp:
        snapshot_download(HF_REPO, allow_patterns=prefix.rstrip("/") + "/*", local_dir=tmp, token=os.environ["HF_TOKEN"])
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copytree(Path(tmp) / prefix.rstrip("/"), dest, dirs_exist_ok=True)
    return True


def hf_download_file(path_in_repo: str, dest: Path) -> Path:
    from huggingface_hub import hf_hub_download
    got = hf_hub_download(HF_REPO, path_in_repo, token=os.environ["HF_TOKEN"], local_dir=str(dest.parent / "_dl"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(got, dest)
    return dest


# ----- small utilities ---------------------------------------------------------------------------
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd: list) -> None:
    cmd = [str(c) for c in cmd]
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def read_json(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def has_files(d: Path, pattern: str = "*") -> bool:
    return d.is_dir() and any(d.glob(pattern))


def records_dir() -> str | None:
    rid = os.environ.get("RUN_ID")
    return f"games/{rid}" if rid else None


def datagen_supports_records() -> bool:
    return "--records" in Path(__file__).with_name("datagen.py").read_text()


def py_mod(mod: str, *args) -> list[str]:
    return [sys.executable, "-m", f"bot.training.experts.{mod}", *map(str, args)]


# ----- stages ------------------------------------------------------------------------------------
def stage_datagen(a, name: str) -> None:
    d = work_dir() / "data" / name
    remote = f"{HF_INTERMEDIATE}data/{name}"
    lo, _ = train_seeds(name, a.games, a.seed_base)
    if a.force:  # regenerate (e.g. a different --ticks); the upload below overwrites HF
        shutil.rmtree(d, ignore_errors=True)
    if has_files(d, "shard_*"):
        print(f"[datagen] {name}: local shards exist")
    elif not a.force and hf_list(remote + "/"):
        print(f"[datagen] {name}: shards already on HF, skip")
        return
    else:
        cmd = py_mod("datagen", "--teacher", name, "--games", a.games, "--out", d, "--workers", a.workers, "--seed", lo, "--ticks", a.ticks)
        if records_dir() and datagen_supports_records():
            cmd += ["--records", records_dir(), "--records-games", 20]
        run(cmd)
        (d / "seeds.json").write_text(json.dumps({"start": lo, "stop": lo + a.games, "games": a.games}))
    if a.force or not hf_list(remote + "/"):
        hf_upload_dir(d, remote)  # raises on failure; local copy stays
        print(f"[datagen] {name}: uploaded -> {remote}")


def stage_bc(a, name: str) -> None:
    d, out = work_dir() / "data" / name, work_dir() / "bc" / name
    remote = f"{HF_INTERMEDIATE}bc/{name}"
    if a.force:  # retrain: drop local results; the new upload overwrites HF
        for f in ("bc.pt", "metrics.json", "playcheck.json"):
            (out / f).unlink(missing_ok=True)
    if not a.force and (out / "bc.pt").exists() and (out / "metrics.json").exists():
        print(f"[bc] {name}: local ckpt exists")
    elif not a.force and hf_list(remote + "/bc.pt") and hf_download_dir(remote, out):
        print(f"[bc] {name}: downloaded from HF")
    else:
        if not has_files(d, "shard_*") and not hf_download_dir(f"{HF_INTERMEDIATE}data/{name}", d):
            raise SystemExit(f"[bc] {name}: no data locally or on HF; run datagen first")
        out.mkdir(parents=True, exist_ok=True)
        run(py_mod("bc", "--teacher", name, "--data", d, "--out", out / "bc.pt", "--metrics", out / "metrics.json", *getattr(a, "bc_args", "").split()))
    if a.playcheck and (out / "bc.pt").exists() and not (out / "playcheck.json").exists():
        run_playcheck(a, name, out)  # never raises
    on_hf = bool(hf_list(remote + "/bc.pt")) and not a.force
    if not on_hf:
        hf_upload_dir(out, remote)
    elif (out / "playcheck.json").exists() and not hf_list(remote + "/playcheck.json"):
        hf_upload_file(out / "playcheck.json", f"{remote}/playcheck.json")
    print(f"[bc] {name}: {summary_bc(read_json(out / 'metrics.json'))}")


def tournament_cmd(parts: list[str], lo: int, hi: int, out: Path, workers: int, ticks: int = 200) -> list:
    """Mixed-lobby tournament over eval-style seeds; the first participant is the reference."""
    cmd = [sys.executable, "-m", "bot.training.tournament.run", "--participants", ",".join(parts), "--lobby", "mixed",
           "--seeds", f"{lo}:{hi}", "--out", str(out), "--workers", str(workers), "--reference", parts[0],
           "--ticks", str(ticks)]
    if records_dir():
        cmd += ["--records", records_dir()]
    return cmd


def playcheck_summary(csv_path: Path, teacher: str, bc: str, seeds: list[int]) -> dict:
    """playcheck.json payload from a tournament summary.csv (teacher vs BC net worth)."""
    r = parse_summary_csv(csv_path, teacher, bc, None)
    t, b = r["teacher"], r["bc"]
    return {"mean_net_worth_teacher": t["mean_net_worth"], "mean_net_worth_bc": b["mean_net_worth"],
            "ratio": b["ratio_vs_teacher"], "qualified_teacher": t["qualified"], "qualified_bc": b["qualified"],
            "games": b["games"], "seeds": seeds}


def run_playcheck(a, name: str, out: Path) -> None:
    """Teacher vs BC clone in the eval-seed scheme; writes out/playcheck.json. Errors give ratio null, not a failure."""
    lo = hi = None
    try:
        lo, hi = eval_seeds(name, a.playcheck_games)
        bc = out / "bc.pt"
        tdir = work_dir() / "playcheck" / name
        run(tournament_cmd([f"rule:{name}", f"expert:{bc}"], lo, hi, tdir, a.workers, a.play_ticks))
        res = playcheck_summary(tdir / "summary.csv", name, str(bc), [lo, hi])
    except (Exception, SystemExit) as e:
        print(f"[playcheck] {name}: ERROR {type(e).__name__}: {e}")
        res = {"mean_net_worth_teacher": None, "mean_net_worth_bc": None, "ratio": None, "qualified_teacher": None,
               "qualified_bc": None, "games": a.playcheck_games, "seeds": [lo, hi], "error": f"{type(e).__name__}: {e}"}
    (out / "playcheck.json").write_text(json.dumps(res, indent=1))
    if res["ratio"] is not None:
        print(f"[playcheck] {name} ratio={res['ratio']:.3f} teacher={res['mean_net_worth_teacher']:.0f} "
              f"bc={res['mean_net_worth_bc']:.0f} qualified bc/teacher={res['qualified_bc']}/{res['qualified_teacher']}")


def ppo_finished(state) -> bool:
    return bool(state) and any(state.get(k) for k in ("finished", "done", "complete", "completed"))


def stage_ppo(a, name: str, minutes: float) -> None:
    bc = work_dir() / "bc" / name / "bc.pt"
    out = work_dir() / "ppo" / name
    remote = f"{HF_INTERMEDIATE}ppo/{name}"
    if not bc.exists():
        if not hf_download_dir(f"{HF_INTERMEDIATE}bc/{name}", bc.parent):
            raise SystemExit(f"[ppo] {name}: no bc.pt locally or on HF; run bc first")
    if not (out / "state.json").exists():
        hf_download_dir(remote, out)  # resume from an earlier request, if any
    state = read_json(out / "state.json")
    if ppo_finished(state) and not a.force:
        print(f"[ppo] {name}: already finished, skip")
    else:
        out.mkdir(parents=True, exist_ok=True)
        run(py_mod("ppo_kl", "--strategy", name, "--bc", bc, "--out", out, "--updates", a.updates,
                   "--max-minutes", max(1, int(minutes)), "--resume", "--metrics", out / "metrics.json"))
        hf_upload_dir(out, remote)  # always: a later request resumes from here
        state = read_json(out / "state.json")
    print(f"[ppo] {name}: {'finished' if ppo_finished(state) else 'not finished (resumable)'} state={json.dumps(state)[:300]}")


def parse_summary_csv(path: Path, teacher: str, bc: str, ppo: str | None) -> dict:
    """Mean net worth / qualification / ratio vs teacher per participant, from tournament summary.csv."""
    rows = {r["participant"]: r for r in csv.DictReader(path.open())}
    base = float(rows[f"rule:{teacher}"]["mean"])
    out = {}
    for label, spec in (("teacher", f"rule:{teacher}"), ("bc", f"expert:{bc}"), ("ppo", f"expert:{ppo}" if ppo else None)):
        if spec is None or spec not in rows:
            continue
        r = rows[spec]
        out[label] = {"mean_net_worth": float(r["mean"]), "qualification_rate": float(r["qualification_rate"]),
                      "qualified": round(float(r["qualification_rate"]) * int(r["games"])), "games": int(r["games"]),
                      "ratio_vs_teacher": float(r["mean"]) / base if base else None,
                      "diff_vs_teacher": float(r["diff_vs_ref"] or 0), "mean_rank": float(r["mean_rank"])}
    return out


def pick_ppo_ckpt(d: Path) -> Path | None:
    for n in ("ppo_best.pt", "ppo_last.pt"):
        if (d / n).exists():
            return d / n
    return None


def stage_eval(a, name: str) -> None:
    out = work_dir() / "eval" / name
    res = work_dir() / "eval" / f"{name}.json"
    if res.exists() and not a.force:
        print(f"[eval] {name}: results exist, skip")
        return
    bc = work_dir() / "bc" / name / "bc.pt"
    pdir = work_dir() / "ppo" / name
    if not bc.exists():
        hf_download_dir(f"{HF_INTERMEDIATE}bc/{name}", bc.parent)
    if not bc.exists():
        raise SystemExit(f"[eval] {name}: no bc.pt")
    if pick_ppo_ckpt(pdir) is None:
        hf_download_dir(f"{HF_INTERMEDIATE}ppo/{name}", pdir)
    ppo = pick_ppo_ckpt(pdir)
    lo, hi = eval_seeds(name, a.eval_games)
    parts = [f"rule:{name}", f"expert:{bc}"] + ([f"expert:{ppo}"] if ppo else [])
    run(tournament_cmd(parts, lo, hi, out, a.workers, a.play_ticks))
    result = {"expert": name, "seeds": [lo, hi], "lobby": "mixed", "ppo_ckpt": ppo.name if ppo else None,
              "results": parse_summary_csv(out / "summary.csv", name, str(bc), str(ppo) if ppo else None)}
    res.write_text(json.dumps(result, indent=1))
    hf_upload_file(res, f"{HF_INTERMEDIATE}eval/{name}.json")
    print(f"[eval] {name}: {summary_eval(result)}")


def choose_final(bc: Path, ppo_dir: Path, ev: dict | None) -> tuple[str, Path]:
    """PPO best only when eval shows it did not regress vs BC; no eval or no PPO means BC."""
    ppo = ppo_dir / "ppo_best.pt"
    r = (ev or {}).get("results", {})
    if ppo.exists() and "ppo" in r and "bc" in r and r["ppo"]["mean_net_worth"] >= r["bc"]["mean_net_worth"]:
        return "ppo", ppo
    return "bc", bc


def model_card(name: str, source: str, digest: str, bc_m, ppo_m, ppo_state, ev, seeds: dict, roster: list[str]) -> str:
    j = lambda x: json.dumps(x, indent=1, sort_keys=True)
    held_in = sorted(set(HELD_OUT_STYLES) & set(roster))
    return f"""# SpiceRush expert: {name}

- File: `{HF_FINAL}{name}/expert.pt` (v6 interface, `ExpertPolicy` MLP)
- sha256: `{digest}`
- Weights from: {source.upper()} ({"PPO with KL to the BC expert" if source == "ppo" else "behaviour cloning of the rule teacher `rule:" + name + "`"})
- Held-out styles (never used for evaluation or selection): {", ".join(HELD_OUT_STYLES)}
- Training data seeds: {seeds["train"][0]}:{seeds["train"][1]} (stop excluded). Excluded seed ranges: {", ".join(f"{a}:{b}" for a, b in EXCLUDED_SEEDS)}
- Eval seeds: {seeds["eval"][0]}:{seeds["eval"][1]} (mixed 20-team lobby, paired with the teacher)
- Rival roster in datagen (all rule styles except the teacher): {", ".join(roster)}
- Held-out styles present in that datagen roster: {", ".join(held_in) or "none"}

## BC metrics
```json
{j(bc_m)}
```

## PPO metrics
```json
{j(ppo_m)}
```
PPO state:
```json
{j(ppo_state)}
```

## Evaluation (mean net worth, qualification, ratio vs teacher)
```json
{j(ev)}
```
"""


def stage_publish(a, name: str) -> None:
    base = work_dir()
    bc = base / "bc" / name / "bc.pt"
    pdir = base / "ppo" / name
    if not bc.exists():
        hf_download_dir(f"{HF_INTERMEDIATE}bc/{name}", bc.parent)
    if not (pdir / "state.json").exists():
        hf_download_dir(f"{HF_INTERMEDIATE}ppo/{name}", pdir)
    evp = base / "eval" / f"{name}.json"
    if not evp.exists():
        try:
            hf_download_file(f"{HF_INTERMEDIATE}eval/{name}.json", evp)
        except Exception as e:  # no eval yet: publish BC
            print(f"[publish] {name}: no eval results ({type(e).__name__}); BC will be published")
    remote = f"{HF_FINAL}{name}"
    if not a.force and {f"{remote}/expert.pt", f"{remote}/MODEL_CARD.md"} <= set(hf_list(remote + "/")):
        print(f"[publish] {name}: already published, skip (use --force to redo)")
        return
    if not bc.exists():
        raise SystemExit(f"[publish] {name}: no bc.pt")
    ev = read_json(evp)
    source, ckpt = choose_final(bc, pdir, ev)
    out = base / "publish" / name
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ckpt, out / "expert.pt")
    digest = sha256(out / "expert.pt")
    from ..simulator.rival_styles import STYLES
    roster = sorted(s for s in STYLES if s != name and s not in HELD_OUT_STYLES)
    seeds = {"train": (lambda d: [d["start"], d["stop"]])(read_json(base / "data" / name / "seeds.json") or
                                                          dict(zip(("start", "stop"), train_seeds(name, a.games, a.seed_base)))),
             "eval": list(eval_seeds(name, a.eval_games))}
    (out / "MODEL_CARD.md").write_text(model_card(
        name, source, digest, read_json(base / "bc" / name / "metrics.json"), read_json(pdir / "metrics.json"),
        read_json(pdir / "state.json"), ev, seeds, roster))
    hf_upload_file(out / "expert.pt", f"{remote}/expert.pt")
    hf_upload_file(out / "MODEL_CARD.md", f"{remote}/MODEL_CARD.md")
    verify_published(name, digest, base / "publish" / "_verify" / name / "expert.pt")
    print(f"[publish] {name}: {source} sha256={digest[:16]} verified")


def verify_published(name: str, digest: str, dest: Path) -> None:
    got = hf_download_file(f"{HF_FINAL}{name}/expert.pt", dest)
    if sha256(got) != digest:
        raise SystemExit(f"[publish] {name}: sha256 mismatch after download")
    import torch
    from ..checkpoint import validate_v6
    validate_v6(torch.load(got, map_location="cpu", weights_only=False))


# ----- summary -----------------------------------------------------------------------------------
def _g(d, *keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def summary_bc(m) -> str:
    if not m:
        return "-"
    return " ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in list(m.items())[:6]
                    if not isinstance(v, (dict, list)))


def summary_eval(ev) -> str:
    r = (ev or {}).get("results", {})
    f = lambda k: (f"{r[k]['mean_net_worth']:.0f} ({r[k]['ratio_vs_teacher']:.2f}x, q={r[k]['qualified']}/{r[k]['games']})"
                   if k in r else "-")
    return f"teacher {f('teacher')} | bc {f('bc')} | ppo {f('ppo')}"


def stage_summary(a, names: list[str]) -> None:
    base = work_dir()
    print(f"{'expert':<17}{'BC':<44}{'PPO state':<30}eval")
    for n in names:
        bc = read_json(base / "bc" / n / "metrics.json")
        st = read_json(base / "ppo" / n / "state.json")
        ev = read_json(base / "eval" / f"{n}.json")
        try:  # HF fills gaps
            if ev is None:
                ev = read_json(hf_download_file(f"{HF_INTERMEDIATE}eval/{n}.json", base / "eval" / f"{n}.json"))
        except Exception:
            pass
        ps = "-" if st is None else ("finished" if ppo_finished(st) else "running") + " " + str(
            _g(st, "update") or _g(st, "updates") or "")
        print(f"{n:<17}{summary_bc(bc)[:42]:<44}{ps:<30}{summary_eval(ev)}")


# ----- CLI ---------------------------------------------------------------------------------------
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=STAGES)
    ap.add_argument("--experts", default=",".join(KEPT), help="comma list (default: all 13)")
    ap.add_argument("--games", type=int, default=200)
    ap.add_argument("--seed-base", type=int, default=0, help="offset inside the expert's 1000-seed slot")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--max-minutes", type=float, default=60.0, help="ppo: total budget, split evenly over experts")
    ap.add_argument("--updates", type=int, default=1000, help="ppo: update cap")
    ap.add_argument("--eval-games", type=int, default=50)
    ap.add_argument("--no-playcheck", dest="playcheck", action="store_false", help="bc: skip the teacher-vs-BC play check")
    ap.add_argument("--playcheck-games", type=int, default=20, help="bc: play-check games (eval seeds, max 100)")
    ap.add_argument("--bc-args", default="", help="bc: extra flags for bc.py, e.g. '--ordinal-smooth 0.1'")
    ap.add_argument("--ticks", default="200,500,1000", help="datagen: playing-tick horizons cycled over the games (the official length is unknown)")
    ap.add_argument("--play-ticks", type=int, default=200, help="play-check/eval games length")
    ap.add_argument("--force", action="store_true", help="redo ppo/eval/publish even when finished")
    a = ap.parse_args(argv)
    a.experts = [e for e in a.experts.split(",") if e]
    for e in a.experts:
        _check_expert(e)
    return a


def main(argv=None) -> None:
    a = parse_args(argv)
    t0 = time.time()
    if a.stage == "summary":
        stage_summary(a, a.experts)
        return
    for i, n in enumerate(a.experts):
        if a.stage == "ppo":
            left = a.max_minutes * 60 - (time.time() - t0)
            stage_ppo(a, n, left / 60 / (len(a.experts) - i))
        else:
            {"datagen": stage_datagen, "bc": stage_bc, "eval": stage_eval, "publish": stage_publish}[a.stage](a, n)


if __name__ == "__main__":
    main()

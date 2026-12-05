import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bot.training.experts import r5


class Fake:
    """In-memory HF replacement: records uploads, serves lists."""

    def __init__(self, remote=()):
        self.remote, self.uploads = set(remote), []

    def patch(self, tmp):
        env = mock.patch.dict("os.environ", {"R5_DIR": tmp, "HF_TOKEN": "x"})
        return [env, mock.patch.object(r5, "hf_list", lambda p: sorted(f for f in self.remote if f.startswith(p))),
                mock.patch.object(r5, "hf_upload_dir", lambda l, p: self.uploads.append(("dir", p))),
                mock.patch.object(r5, "hf_upload_file", lambda l, p: self.uploads.append(("file", p))),
                mock.patch.object(r5, "hf_download_dir", lambda p, d: False)]


def enter(tc, patches):
    for p in patches:
        p.start()
        tc.addCleanup(p.stop)


class ConstantsTests(unittest.TestCase):
    def test_thirteen_unique_and_styles_exist(self):
        from bot.training.simulator.rival_styles import STYLES
        self.assertEqual(len(set(r5.KEPT)), 13)
        self.assertTrue(set(r5.KEPT) <= set(STYLES))
        self.assertFalse(set(r5.KEPT) & set(r5.HELD_OUT_STYLES))

    def test_seed_ranges_safe_and_disjoint(self):
        used = []
        for n in r5.KEPT:
            for lo, hi in (r5.train_seeds(n, 200), r5.train_seeds(n, 1000, 0), r5.eval_seeds(n, 50)):
                self.assertGreaterEqual(lo, 20000)
                for a, b in r5.EXCLUDED_SEEDS:
                    self.assertFalse(lo < b and a < hi, (n, lo, hi))
            used += [r5.train_seeds(n, 1000), r5.eval_seeds(n, 100)]
        used.sort()
        for (_, h1), (l2, _) in zip(used, used[1:]):
            self.assertLessEqual(h1, l2)

    def test_bad_seed_args_rejected(self):
        with self.assertRaises(SystemExit):
            r5.train_seeds("sniper", 1001)
        with self.assertRaises(SystemExit):
            r5.train_seeds("nope", 10)


class ArgTests(unittest.TestCase):
    def test_defaults_and_flags(self):
        a = r5.parse_args(["bc"])
        self.assertEqual(a.experts, r5.KEPT)
        a = r5.parse_args(["ppo", "--experts", "sniper,value", "--games", "5", "--max-minutes", "30", "--seed-base", "7"])
        self.assertEqual((a.experts, a.games, a.max_minutes, a.seed_base), (["sniper", "value"], 5, 30.0, 7))

    def test_rejects_unknown(self):
        with self.assertRaises(SystemExit):
            r5.parse_args(["bc", "--experts", "style_switcher"])
        with self.assertRaises(SystemExit):
            r5.parse_args(["nostage"])


class CardTests(unittest.TestCase):
    def test_model_card(self):
        card = r5.model_card("sniper", "bc", "ab" * 32, {"acc": 0.9}, None, None,
                             {"results": {"bc": {"mean_net_worth": 1}}}, {"train": [21000, 21200], "eval": [40300, 40350]},
                             ["strong", "zone_portfolio"])
        for s in ("sha256: `" + "ab" * 32, "21000:21200", "5000:5050", "10000:10050", "style_switcher", "BC", "zone_portfolio"):
            self.assertIn(s, card)

    def test_choose_final(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "ppo_best.pt").write_bytes(b"x")
            ev = lambda p, b: {"results": {"ppo": {"mean_net_worth": p}, "bc": {"mean_net_worth": b}}}
            self.assertEqual(r5.choose_final(Path("bc.pt"), d, ev(10, 5))[0], "ppo")
            self.assertEqual(r5.choose_final(Path("bc.pt"), d, ev(4, 5))[0], "bc")
            self.assertEqual(r5.choose_final(Path("bc.pt"), d, None)[0], "bc")

    def test_parse_summary_csv(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.csv"
            p.write_text("lobby,participant,games,mean,sd,diff_vs_ref,diff_ci_low,diff_ci_high,qualification_rate,mean_rank,mean_stores\n"
                         "mixed,rule:a,50,100,1,0,,,0.8,3,2\nmixed,expert:b.pt,50,90,1,-10,,,0.5,4,2\n")
            r = r5.parse_summary_csv(p, "a", "b.pt", None)
            self.assertAlmostEqual(r["bc"]["ratio_vs_teacher"], 0.9)
            self.assertEqual(r["bc"]["qualified"], 25)
            self.assertNotIn("ppo", r)


class StageTests(unittest.TestCase):
    def args(self, *extra):
        return r5.parse_args(["datagen", "--experts", "sniper", "--games", "4", "--workers", "1", *extra])

    def test_datagen_runs_then_skips(self):
        with tempfile.TemporaryDirectory() as t:
            fake = Fake()
            enter(self, fake.patch(t))
            calls = []

            def fake_run(cmd):
                calls.append(cmd)
                d = Path(cmd[cmd.index("--out") + 1])
                d.mkdir(parents=True, exist_ok=True)
                (d / "shard_00.pt").write_bytes(b"s")

            with mock.patch.object(r5, "run", fake_run):
                r5.stage_datagen(self.args(), "sniper")
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0][calls[0].index("--seed") + 1], str(r5.train_seeds("sniper", 4)[0]))
                self.assertEqual(fake.uploads, [("dir", "r5/data/sniper")])
                fake.remote.add("r5/data/sniper/shard_00.pt")
                r5.stage_datagen(self.args(), "sniper")  # local + HF: nothing new
                self.assertEqual((len(calls), len(fake.uploads)), (1, 1))

    def test_datagen_skips_when_only_on_hf(self):
        with tempfile.TemporaryDirectory() as t:
            fake = Fake({"r5/data/sniper/shard_00.pt"})
            enter(self, fake.patch(t))
            with mock.patch.object(r5, "run", side_effect=AssertionError("must not run")):
                r5.stage_datagen(self.args(), "sniper")
            self.assertEqual(fake.uploads, [])

    def test_datagen_upload_failure_is_loud_and_keeps_local(self):
        with tempfile.TemporaryDirectory() as t:
            fake = Fake()
            enter(self, fake.patch(t))

            def fake_run(cmd):
                d = Path(cmd[cmd.index("--out") + 1])
                d.mkdir(parents=True)
                (d / "shard_00.pt").write_bytes(b"s")

            with mock.patch.object(r5, "run", fake_run), mock.patch.object(r5, "hf_upload_dir", side_effect=RuntimeError("hf")):
                with self.assertRaises(RuntimeError):
                    r5.stage_datagen(self.args(), "sniper")
            self.assertTrue((Path(t) / "data" / "sniper" / "shard_00.pt").exists())

    def test_ppo_skips_finished_and_uploads_after_run(self):
        with tempfile.TemporaryDirectory() as t:
            fake = Fake()
            enter(self, fake.patch(t))
            bc = Path(t) / "bc" / "sniper"
            bc.mkdir(parents=True)
            (bc / "bc.pt").write_bytes(b"b")
            a = r5.parse_args(["ppo", "--experts", "sniper", "--max-minutes", "10"])
            calls = []

            def fake_run(cmd):
                calls.append(cmd)
                out = Path(cmd[cmd.index("--out") + 1])
                (out / "state.json").write_text(json.dumps({"finished": len(calls) > 0}))

            with mock.patch.object(r5, "run", fake_run):
                r5.stage_ppo(a, "sniper", 10)
                self.assertIn("--resume", calls[0])
                self.assertEqual(fake.uploads, [("dir", "r5/ppo/sniper")])
                r5.stage_ppo(a, "sniper", 10)
                self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()


class PlaycheckTests(unittest.TestCase):
    CSV = ("lobby,participant,games,mean,sd,diff_vs_ref,diff_ci_low,diff_ci_high,qualification_rate,mean_rank,mean_stores\n"
           "mixed,rule:sniper,20,1000,1,0,,,0.5,3,2\nmixed,expert:/x/bc.pt,20,900,1,-100,,,0.25,4,2\n")

    def test_args(self):
        a = r5.parse_args(["bc"])
        self.assertEqual((a.playcheck, a.playcheck_games), (True, 20))
        a = r5.parse_args(["bc", "--no-playcheck", "--playcheck-games", "5"])
        self.assertEqual((a.playcheck, a.playcheck_games), (False, 5))

    def test_summary(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "summary.csv"
            p.write_text(self.CSV)
            s = r5.playcheck_summary(p, "sniper", "/x/bc.pt", [40400, 40420])
            self.assertEqual((s["mean_net_worth_teacher"], s["mean_net_worth_bc"]), (1000.0, 900.0))
            self.assertAlmostEqual(s["ratio"], 0.9)
            self.assertEqual((s["qualified_teacher"], s["qualified_bc"], s["games"], s["seeds"]), (10, 5, 20, [40400, 40420]))

    def run_stage(self, fake_run, **extra):
        with tempfile.TemporaryDirectory() as t:
            fake = Fake()
            enter(self, fake.patch(t))
            (Path(t) / "data" / "sniper").mkdir(parents=True)
            (Path(t) / "data" / "sniper" / "shard_00.pt").write_bytes(b"s")
            with mock.patch.object(r5, "run", fake_run):
                r5.stage_bc(r5.parse_args(["bc", "--experts", "sniper", "--workers", "1", *extra]), "sniper")
            pc = r5.read_json(Path(t) / "bc" / "sniper" / "playcheck.json")
            return pc, fake.uploads

    def test_stage_runs_playcheck(self):
        calls = []

        def fake_run(cmd):
            calls.append(cmd)
            if "bot.training.experts.bc" in cmd:
                out = Path(cmd[cmd.index("--out") + 1])
                out.write_bytes(b"c")
                Path(cmd[cmd.index("--metrics") + 1]).write_text("{}")
            else:
                d = Path(cmd[cmd.index("--out") + 1])
                d.mkdir(parents=True)
                bc = cmd[cmd.index("--participants") + 1].split(",")[1][len("expert:"):]
                (d / "summary.csv").write_text(PlaycheckTests.CSV.replace("/x/bc.pt", bc))

        pc, uploads = self.run_stage(fake_run)
        lo = r5.eval_seeds("sniper", 20)[0]
        self.assertEqual(calls[1][calls[1].index("--seeds") + 1], f"{lo}:{lo + 20}")
        self.assertAlmostEqual(pc["ratio"], 0.9)
        self.assertEqual(uploads, [("dir", "r5/bc/sniper")])

    def test_stage_survives_playcheck_error_and_can_skip(self):
        def failing(cmd):
            if "bot.training.experts.bc" in cmd:
                Path(cmd[cmd.index("--out") + 1]).write_bytes(b"c")
                Path(cmd[cmd.index("--metrics") + 1]).write_text("{}")
            else:
                raise RuntimeError("boom")

        pc, uploads = self.run_stage(failing)
        self.assertIsNone(pc["ratio"])
        self.assertIn("boom", pc["error"])
        self.assertEqual(uploads, [("dir", "r5/bc/sniper")])
        pc, _ = self.run_stage(failing, "--no-playcheck")
        self.assertIsNone(pc)

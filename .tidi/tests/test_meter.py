"""Time and token measurement per agent (tidi_meter), the analysis.md report and the hook that keeps it fresh."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tidi_local import Base, agent_post, run_hook, T  # noqa: E402
import tidi_meter as M  # noqa: E402


def row(ts, kind="assistant", mid="m1", usage=None, tools=0, model="claude-sonnet-5-5"):
    r = {"type": kind, "timestamp": ts}
    if kind == "assistant":
        r["message"] = {"id": mid, "model": model, "content": [{"type": "tool_use"}] * tools,
                        "usage": usage or {"input_tokens": 1, "output_tokens": 10, "cache_read_input_tokens": 100,
                                           "cache_creation_input_tokens": 1000}}
    return json.dumps(r) + "\n"


class ScanTest(unittest.TestCase):
    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as f:
            f.write(text)
        return path

    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp()

    def test_a_message_split_over_several_lines_counts_once_with_its_final_usage(self):
        text = (row("2026-12-05T10:00:00Z", mid="m1", usage={"input_tokens": 5, "output_tokens": 3}) +
                row("2026-12-05T10:00:10Z", mid="m1", usage={"input_tokens": 5, "output_tokens": 120}, tools=2) +
                row("2026-12-05T10:00:20Z", kind="user") +
                row("2026-12-05T10:00:30Z", mid="m2", usage={"input_tokens": 7, "output_tokens": 50}))
        t = M.totals(M.scan(self.write("a.jsonl", text)))
        self.assertEqual((t["turns"], t["input"], t["output"]), (2, 12, 170))
        self.assertEqual(t["span_sec"], 30)

    def test_waiting_longer_than_five_minutes_is_not_active_time(self):
        text = (row("2026-12-05T10:00:00Z", mid="a") + row("2026-12-05T10:01:00Z", mid="b") +
                row("2026-12-05T10:31:00Z", mid="c") + row("2026-12-05T10:31:30Z", mid="d"))
        t = M.totals(M.scan(self.write("a.jsonl", text)))
        self.assertEqual((t["span_sec"], t["active_sec"]), (1890, 90))

    def test_reading_in_two_steps_equals_reading_once_and_waits_for_a_half_written_line(self):
        lines = [row(f"2026-12-05T10:00:{i:02d}Z", mid=f"m{i}") for i in range(6)]
        whole = M.totals(M.scan(self.write("w.jsonl", "".join(lines))))
        path = self.write("p.jsonl", "".join(lines[:3]) + lines[3][:20])         # the fourth line is half written
        st = M.scan(path)
        self.assertEqual(M.totals(st)["turns"], 3)
        with open(path, "w") as f:
            f.write("".join(lines))
        self.assertEqual(M.totals(M.scan(path, st)), whole)

    def test_a_window_keeps_only_the_lines_inside_it(self):
        text = row("2026-12-05T09:00:00Z", mid="old") + row("2026-12-05T10:00:00Z", mid="in") + row("2026-12-05T11:00:00Z", mid="late")
        lo, hi = M._ts("2026-12-05T09:30:00Z"), M._ts("2026-12-05T10:30:00Z")
        self.assertEqual(M.totals(M.scan(self.write("l.jsonl", text), since=lo, until=hi, whole=True))["turns"], 1)


class AnalysisTest(Base):
    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, "claude-home")
        self._old = os.environ.get("TIDI_CLAUDE_HOME")
        os.environ["TIDI_CLAUDE_HOME"] = self.home
        os.makedirs(os.path.join(self.root, "plans", "p1"))
        self.ok("wf", "start", "--level", "2", "--task", "CRUD for staff", "--plan-dir", "plans/p1",
                env={"CLAUDE_CODE_SESSION_ID": "sess-1", "TIDI_CLAUDE_HOME": self.home})

    def tearDown(self):
        if self._old is None:
            os.environ.pop("TIDI_CLAUDE_HOME", None)
        else:
            os.environ["TIDI_CLAUDE_HOME"] = self._old
        super().tearDown()

    def transcript(self, agent_id, text):
        d = os.path.join(self.home, "projects", "proj", "sess-1", "subagents")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, f"agent-{agent_id}.jsonl"), "w") as f:
            f.write(text)

    def test_the_hook_keeps_numbers_fresh_and_analysis_writes_the_report_into_the_plan_folder(self):
        self.transcript("apo-1", row("2026-12-05T10:00:00Z", mid="a", usage={"input_tokens": 10, "output_tokens": 500,
                                                                          "cache_read_input_tokens": 90000}) +
                        row("2026-12-05T10:02:00Z", mid="b", tools=3))
        self.assertEqual(run_hook(self.root, agent_post("po", "apo-1"), "sess-1").returncode, 0)
        meter = self.state_file("workflows", self.state()["id"], "meter.json")
        po = meter["agents"]["apo-1"]
        self.assertEqual((po["name"], po["turns"], po["tools"], po["output"]), ("po", 2, 3, 510))
        self.assertEqual(po["cache_read"], 90100)
        # more lines are written later; the next hook event reads only those
        with open(os.path.join(self.home, "projects", "proj", "sess-1", "subagents", "agent-apo-1.jsonl"), "a") as f:
            f.write(row("2026-12-05T10:03:00Z", mid="c", usage={"input_tokens": 1, "output_tokens": 40}))
        run_hook(self.root, {"hook_event_name": "TeammateIdle", "agent_id": "apo-1", "agent_type": "po",
                             "teammate_name": "po", "team_name": "session-abcd1234"}, "sess-1")
        self.assertEqual(self.state_file("workflows", self.state()["id"], "meter.json")["agents"]["apo-1"]["output"], 550)
        out = self.ok("analysis", "--write", env={"TIDI_CLAUDE_HOME": self.home}).stdout
        report = os.path.join(self.root, "plans", "p1", "analysis.md")
        self.assertTrue(os.path.exists(report), out)
        with open(report) as f:
            text = f.read()
        for must in ("# Analysis: CRUD for staff", "## Agents", "| po |", "## By role", "How to read this"):
            self.assertIn(must, text)

    def test_writing_analysis_does_not_make_the_plan_approval_stale(self):
        rt = T.Runtime(self.root)
        wf = rt.require()
        with open(os.path.join(self.root, "plans", "p1", "plan.md"), "w") as f:
            f.write("# plan\n")
        before = rt.hashes(wf)["plan"]
        self.ok("analysis", "--write", env={"TIDI_CLAUDE_HOME": self.home})
        self.assertEqual(rt.hashes(wf)["plan"], before)

    def test_an_agent_without_a_transcript_shows_zeros_and_nothing_breaks(self):
        run_hook(self.root, agent_post("ba", "aba-9"), "sess-1")
        d = json.loads(self.ok("analysis", "--json", env={"TIDI_CLAUDE_HOME": self.home}).stdout)
        self.assertEqual([(a["name"], a["turns"], a["output"]) for a in d["agents"]], [("ba", 0, 0)])

    def state_file(self, *parts):
        with open(os.path.join(self.root, ".tidi", "runtime", *parts)) as f:
            return json.load(f)


if __name__ == "__main__":
    unittest.main()

"""End-to-end tests on the fictional sample tree: python3 -m unittest discover tests"""
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "tests"))
import sample_tree  # noqa: E402


def fhk(project, *args, check=True):
    env = dict(os.environ, PYTHONPATH=str(KIT), FHK_PROJECT=str(project))
    r = subprocess.run([sys.executable, "-m", "kit", *args], cwd=project, env=env,
                       capture_output=True, text=True)
    if check and r.returncode:
        raise AssertionError(f"fhk {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r


class SampleProject(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.project = cls.tmp / "sample"
        env = dict(os.environ, PYTHONPATH=str(KIT))
        subprocess.run([sys.executable, "-m", "kit", "init", str(cls.project), "--title", "Sample"],
                       check=True, env=env, capture_output=True)
        sample_tree.build(str(cls.project / "data" / "data.db"))
        fhk(cls.project, "research", "init")
        cls.build = fhk(cls.project, "build").stdout
        cls.page = (cls.project / "site" / "index.html").read_text()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_figures_filled(self):
        for name in ("stream", "bars", "sankey", "alluvial", "crossings"):
            block = re.search(rf"<!-- CHART:{name} -->(.*?)<!-- /CHART:{name} -->", self.page, re.S)
            self.assertIsNotNone(block, name)
            self.assertRegex(block.group(1), r"<svg|<div class=", name)

    def test_build_is_deterministic(self):
        self.assertEqual(fhk(self.project, "build", "--check").returncode, 0)

    def test_check_passes_and_no_living_names(self):
        out = fhk(self.project, "check").stdout
        self.assertIn("all checks pass", out)
        for name in ("Rowan Lockridge", "Avery Lockridge", "Quinn Haupt"):
            self.assertNotIn(name, self.page)

    def test_living_name_fails_check(self):
        page = self.project / "site" / "index.html"
        original = page.read_text()
        try:
            con = sqlite3.connect(self.project / "data" / "data.db")
            name = con.execute("SELECT name FROM fs_persons WHERE living=1 AND generation=1").fetchone()[0]
            page.write_text(original.replace("</main>", f"<p>{name}</p></main>"))
            r = fhk(self.project, "check", check=False)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("LIVING PERSON NAMED", r.stdout + r.stderr)
        finally:
            page.write_text(original)

    def test_crossings_account_for_every_immigrant(self):
        m = re.search(r"immigrants · (\d+) in \d+ crossings: (.*)", self.build)
        total = int(m.group(1))
        parts = [int(x) for x in re.findall(r" (\d+)(?:,|$)", m.group(2))]
        self.assertEqual(sum(parts), total)

    def test_research_round_trip(self):
        r = fhk(self.project, "source", "add", "--title", "Test Register", "--kind", "archive",
                "--reliability", "primary")
        self.assertIn("test-register", r.stdout)
        pid = sqlite3.connect(self.project / "data" / "data.db").execute(
            "SELECT pid FROM fs_persons WHERE living=0 AND generation=4 LIMIT 1").fetchone()[0]
        fhk(self.project, "finding", "add", "--pid", pid, "--claim", "Was a sea captain",
            "--verdict", "refuted", "--reasoning", "Inland farmer in every record",
            "--section", "legends", "--source", "test-register:refutes:p.1")
        fhk(self.project, "build")
        ruled = (self.project / "site" / "ruled-out.html").read_text()
        self.assertIn("Was a sea captain", ruled)
        self.assertIn("Was a sea captain", fhk(self.project, "finding", "list", "--pid", pid).stdout)

    def test_person_dossier_refuses_living(self):
        root = sqlite3.connect(self.project / "data" / "data.db").execute(
            "SELECT pid FROM fs_persons WHERE generation=0").fetchone()[0]
        self.assertNotEqual(fhk(self.project, "person", root, check=False).returncode, 0)

    def test_status_names_next_step(self):
        out = fhk(self.project, "status").stdout
        self.assertIn("ok  tree exported", out)
        self.assertIn("next: follow prompts/08-crossings.md", out)

    def test_init_writes_agent_files(self):
        self.assertEqual((self.project / "CLAUDE.md").read_text().strip(), "@AGENTS.md")
        self.assertIn("fhk status", (self.project / "AGENTS.md").read_text())
        import json
        perms = json.loads((self.project / ".claude" / "settings.json").read_text())["permissions"]
        self.assertIn("Bash(fhk status)", perms["allow"])
        self.assertIn("Read(/data/**)", perms["deny"])
        self.assertIn(".claude/settings.local.json", (self.project / ".gitignore").read_text())

    def test_sync_needs_login(self):
        r = fhk(self.project, "sync", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fhk login", r.stdout)

    def test_candidates(self):
        fhk(self.project, "candidates")
        text = (self.project / "research" / "candidates.md").read_text()
        self.assertIn("## 2. The crossings", text)
        self.assertNotIn("Rowan", text)


if __name__ == "__main__":
    unittest.main()

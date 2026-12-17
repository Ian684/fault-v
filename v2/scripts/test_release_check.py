import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("release_check.py").resolve()
SHA = hashlib.sha256(b"abc").hexdigest()


class ReleaseCheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "sub/a b"
        self.file.parent.mkdir()
        self.file.write_bytes(b"abc")
        self.manifest = self.root / "list.json"

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPT), "--root", ".", *args],
            cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_directory_and_list(self):
        (self.root / "sub/0").write_bytes(b"")
        self.cli("build", "list.json", "sub")
        self.cli("build", "other", "sub/a b", "sub/0")
        self.assertEqual(self.manifest.read_bytes(), (self.root / "other").read_bytes())
        self.assertEqual(json.loads(self.manifest.read_bytes())[1],
                         dict(path="sub/a b", size=3, sha256=SHA))
        self.cli("verify", "list.json")
        self.cli("build", "list.json", "sub", code=1)

    def test_corruption_and_removal(self):
        self.cli("build", "list.json", "sub")
        self.file.write_bytes(b"abd")
        self.assertIn("sha256 mismatch", self.cli("verify", "list.json", code=1))
        self.file.write_bytes(b"")
        self.assertIn("size mismatch", self.cli("verify", "list.json", code=1))
        self.file.unlink()
        self.assertIn("missing file", self.cli("verify", "list.json", code=1))

    def test_invalid_manifests(self):
        row = dict(path="sub/a b", size=3, sha256=SHA)
        for obj in ([], {}, [None], [row, row], [dict(row, size=True)],
                    [dict(row, path="../outside")], [dict(row, sha256="oops")]):
            self.manifest.write_text(json.dumps(obj))
            self.cli("verify", "list.json", code=1)
        self.cli("build", "other", "../outside", code=1)

    def fixture(self, index):
        for name in ("LICENSE", "CHANGELOG.md", "RUNBOOK.md"):
            (self.root / name).touch()
        csv = self.root / "docs/acceptance/ACCEPTANCE.csv"
        csv.parent.mkdir(parents=True)
        csv.write_text("ID,evidence_id\nE01,EV-A;ADR-0031;EV-B\nE02,\n")
        path = self.root / "evidence/INDEX.md"
        path.parent.mkdir()
        path.write_text(index, encoding="utf-8")

    def test_index_formats(self):
        self.fixture(f"## EV-B — run\n| EV-A | SIM | `*v2/sub/a b` (log) | `{SHA}` |\n"
                     f"{SHA}  sub/a b\n{SHA} *sub/a b\n"
                     f"| EV-A | SIM | `sub/` | one `{SHA}`, two `{SHA}` |\n"
                     f"- Run: `v2/sub/` result.json sha256 {SHA}.\n")
        for name in ("one", "two", "result.json"):
            (self.file.parent / name).write_bytes(b"abc")
        self.assertIn("6 file checks", self.cli("audit"))
        self.file.write_bytes(b"ABC")
        self.assertEqual(self.cli("audit", code=1).count("sha256 mismatch"), 3)

    def test_historic_data_and_git_versions(self):
        # historic rows warn and never count; data/ resolves to <root>/../../data; path@commit reads git objects
        data = self.root.parent.parent / "data"
        if data.exists():
            self.skipTest("a data folder already exists next to the temp root")
        (data / "x").mkdir(parents=True)
        self.addCleanup(lambda: __import__("shutil").rmtree(data))
        (data / "x/f").write_bytes(b"abc")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "core.autocrlf=false", "add", "sub"], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], cwd=self.root, check=True)
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.root, capture_output=True, text=True).stdout.strip()
        self.file.write_bytes(b"changed")
        bad = hashlib.sha256(b"zzz").hexdigest()
        self.fixture(f"| EV-A | data | `data/x/f` | `{SHA}` |\n"
                     f"| EV-A | old | `sub/a b@{head}` | `{SHA}` |\n"
                     f"| EV-B | old | `sub/a b` | `{bad}` [historic: unverifiable] |\n")
        out = self.cli("audit")
        self.assertIn("WARN", out)
        self.assertIn("2 file checks, 2 exact matches", out)
        self.fixture_index(f"| EV-A | old | `sub/a b@{head}` | `{bad}` |\n| EV-B | x | `data/x/f` | `{bad}` |\n")
        self.assertEqual(self.cli("audit", code=1).count("sha256 mismatch"), 2)

    def fixture_index(self, index):
        (self.root / "evidence/INDEX.md").write_text(index, encoding="utf-8")

    def test_reports_all_gaps(self):
        self.fixture(f"| EV-A | SIM | missing | {SHA} |\n## EV-B2\n"
                     f"| EV-A | SIM | sub/a b | bad |\n{SHA} *../outside\n"
                     f"unmapped {SHA}\nsummary sha256 12345678…\n")
        for name in ("LICENSE", "CHANGELOG.md", "RUNBOOK.md"):
            (self.root / name).unlink()
        (self.root / "RUNBOOK_DRAFT.md").touch()
        out = self.cli("audit", code=1)
        for msg in ("missing evidence ID: EV-B", "missing file: missing", "invalid digest",
                    "outside root", "no associated file", "incomplete digest",
                    "LICENSE", "CHANGELOG.md", "RUNBOOK.md"):
            self.assertIn(msg, out)

    def test_named_external_files_and_full_list(self):
        second = hashlib.sha256(b"xyz").hexdigest()
        self.fixture(f"| EV-A | ROUTED | `sub/` (see `large_artifacts.sha256`) "
                     f"| GDS `{SHA}`, netlist `{second}` |\n"
                     f"| EV-B | manifest | `meta.json` full list `sub/a b` "
                     f"| `{SHA}` (full list) |\n")
        listing = self.file.parent / "large_artifacts.sha256"
        listing.write_text(f"{SHA}  a b\n{second}  design.v\n")
        self.assertIn("missing file: sub/design.v", self.cli("audit", code=1))
        (listing.parent / "design.v").write_bytes(b"xyz")
        self.assertIn("3 exact matches", self.cli("audit"))

    def test_csv_and_line_endings(self):
        lf = hashlib.sha256(b"a\nb").hexdigest()
        self.file.write_bytes(b"a\r\nb")
        self.fixture(f"## EV-A\n| EV-B | SIM | `sub/a b` | {lf} |\n")
        self.assertIn("sha256 mismatch", self.cli("audit", code=1))
        self.file.write_bytes(b"a\nb")
        self.cli("audit")
        (self.root / "docs/acceptance/ACCEPTANCE.csv").write_text("ID,evidence_id\nE01\n")
        self.assertIn("malformed acceptance row", self.cli("audit", code=1))


if __name__ == "__main__":
    unittest.main()

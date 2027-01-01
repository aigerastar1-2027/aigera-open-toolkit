import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from preflight import review, main, MAX_BYTES


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")

    def codes(self, required=()):
        return {item["code"] for item in review(self.root, required)["findings"]}

    def test_clean(self):
        self.write("README.md", "# Example")
        self.assertEqual(self.codes(["README.md"]), set())

    def test_missing(self):
        self.assertIn("missing-required-file", self.codes(["README.md"]))

    def test_env_and_example(self):
        self.write(".env.example", "TOKEN=placeholder")
        self.assertFalse(self.codes())
        self.write(".env", "TOKEN=example")
        self.assertIn("environment-file", self.codes())

    def test_no_secret_values_in_report(self):
        fake = "example-not-a-real-secret"
        self.write("config.py", 'password = "' + fake + '"')
        result = review(self.root)
        self.assertIn("credential-literal", self.codes())
        self.assertNotIn(fake, json.dumps(result))

    def test_key_marker(self):
        self.write("notes.txt", "-----BEGIN " + "PRIVATE KEY-----")
        self.assertIn("private-key", self.codes())

    def test_excluded_dependency(self):
        self.write("node_modules/pkg/.env", "example")
        self.assertFalse(self.codes())

    def test_large_text(self):
        self.write("huge.txt", "a" * (MAX_BYTES + 1))
        self.assertIn("large-text-skipped", self.codes())

    def test_traversal(self):
        with self.assertRaises(ValueError):
            review(self.root, ["../outside"])

    def test_symlink(self):
        (self.root / "link.txt").symlink_to("/not-a-real-file")
        self.assertIn("symlink-skipped", self.codes())

    def test_json_exit(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            self.assertEqual(main([str(self.root), "--require", "README.md", "--json"]), 1)
        self.assertEqual(json.loads(buffer.getvalue())["findings"][0]["code"], "missing-required-file")


if __name__ == "__main__":
    unittest.main()

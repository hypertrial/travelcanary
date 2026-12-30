import hashlib
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import verify_release as v


def sha(data):
    return hashlib.sha256(data).hexdigest()


class VerificationTests(unittest.TestCase):
    def test_sums_requires_exact_inventory_and_independent_digest(self):
        data = (sha(b"zip") + "  evidence.zip\n").encode()
        self.assertEqual(v.check_sums(data, sha(data)), sha(b"zip"))
        for bad in (data + data, data.rstrip(b"\n"), data.replace(b"evidence.zip", b"other.zip")):
            with self.assertRaises(ValueError):
                v.check_sums(bad, sha(bad))
        with self.assertRaises(ValueError):
            v.check_sums(data, "0" * 64)

    def test_safe_extraction_and_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            archive = Path(d) / "test.zip"
            contents = {f"TravelCanary-v1/{n}": (v.HERE / "methods" / n).read_bytes() for n in v.METHODS}
            contents["TravelCanary-v1/data.txt"] = b"fixture"
            expected = {name: sha(data) for name, data in contents.items()}

            def write(items):
                with zipfile.ZipFile(archive, "w") as z:
                    for name, data in items:
                        z.writestr(name, data)

            with (
                patch.object(v, "inventory", return_value=expected),
                patch.object(v.subprocess, "run") as run,
            ):
                write(contents.items())
                v.replay(archive)
                self.assertEqual(run.call_count, 2)
                for items in (
                    list(contents.items())[:-1],
                    list(contents.items()) + [("TravelCanary-v1/extra", b"x")],
                    list(contents.items()) + [("../escape", b"x")],
                    [(k, b"changed" if k.endswith("data.txt") else x) for k, x in contents.items()],
                ):
                    write(items)
                    with self.assertRaises(ValueError):
                        v.replay(archive)

    def test_rejects_directory_nul_and_mismatched_member_type(self):
        with tempfile.TemporaryDirectory() as d:
            archive = Path(d) / "test.zip"
            contents = {f"TravelCanary-v1/{n}": (v.HERE / "methods" / n).read_bytes() for n in v.METHODS}
            contents["TravelCanary-v1/data.txt"] = b"fixture"
            expected = {name: sha(data) for name, data in contents.items()}

            def write(extra=None, bad_type=False):
                with zipfile.ZipFile(archive, "w") as z:
                    for name, data in contents.items():
                        info = zipfile.ZipInfo(name)
                        if bad_type and name.endswith("data.txt"):
                            info.create_system = 3
                            info.external_attr = (stat.S_IFDIR | 0o755) << 16
                        z.writestr(info, data)
                    if extra:
                        z.writestr(extra, b"")

            with patch.object(v, "inventory", return_value=expected), patch.object(v.subprocess, "run"):
                write(extra="TravelCanary-v1/")
                with self.assertRaises(ValueError):
                    v.replay(archive)
                write(bad_type=True)
                with self.assertRaises(ValueError):
                    v.replay(archive)
                write()
                raw = archive.read_bytes().replace(b"data.txt", b"data\x00txt")
                archive.write_bytes(raw)
                with self.assertRaises(ValueError):
                    v.replay(archive)

    def test_prepare_help_and_size_bound(self):
        script = str(v.HERE / "prepare_release.py")
        result = subprocess.run([sys.executable, "-I", "-B", script, "--help"], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            archive = root / "large.zip"
            with archive.open("wb") as f:
                f.truncate(v.LIMIT + 1)
            target = root / "candidate"
            result = subprocess.run(
                [sys.executable, "-I", "-B", script, "--evidence", str(archive), "--output", str(target)],
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"invalid evidence size", result.stderr)
            self.assertFalse(target.exists())

    def test_candidate_exact_assets_and_zip_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "evidence.zip").write_bytes(b"zip")
            sums = (sha(b"zip") + "  evidence.zip\n").encode()
            (root / "SHA256SUMS").write_bytes(sums)
            with patch.object(v, "replay") as run:
                v.offline(root, sha(sums))
                run.assert_called_once()
                (root / "extra").write_text("x")
                with self.assertRaises(ValueError):
                    v.offline(root, sha(sums))
                (root / "extra").unlink()
                (root / "evidence.zip").write_bytes(b"bad")
                with self.assertRaises(ValueError):
                    v.offline(root, sha(sums))

    def test_preparation_failure_removes_partial_output(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            bad = root / "bad.zip"
            bad.write_bytes(b"not a zip")
            target = root / "candidate"
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(v.HERE / "prepare_release.py"),
                    "--evidence",
                    str(bad),
                    "--output",
                    str(target),
                ],
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"BadZipFile", result.stderr)
            self.assertFalse(target.exists())
            link = root / "link.zip"
            link.symlink_to(bad)
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(v.HERE / "prepare_release.py"),
                    "--evidence",
                    str(link),
                    "--output",
                    str(target),
                ],
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"regular, non-symlink file", result.stderr)
            self.assertFalse(target.exists())

    def test_remote_happy_path(self):
        commit = "a" * 40
        payload = b"fixture"
        sums = (sha(payload) + "  evidence.zip\n").encode()
        assets = [
            dict(
                id=i, name=n, size=len(data), state="uploaded", browser_download_url="https://github.com/" + n
            )
            for i, (n, data) in enumerate((("evidence.zip", payload), ("SHA256SUMS", sums)))
        ]
        release = dict(id=1, tag_name=v.TAG, draft=False, prerelease=False, immutable=True, assets=assets)
        with (
            patch.object(v, "api", return_value=release),
            patch.object(v, "release_commit", return_value=commit),
            patch.object(
                v, "fetch", side_effect=lambda url, limit: sums if url.endswith("SHA256SUMS") else payload
            ),
            patch.object(v, "replay") as run,
        ):
            v.remote(commit, sha(sums))
            run.assert_called_once()

    def test_remote_requires_immutable_release_and_matching_commit(self):
        commit = "a" * 40
        release = {"tag_name": v.TAG, "draft": False, "prerelease": False, "immutable": False}
        with patch.object(v, "api", return_value=release):
            with self.assertRaises(ValueError):
                v.remote(commit, "b" * 64)
        release["immutable"] = True
        with (
            patch.object(v, "api", return_value=release),
            patch.object(v, "release_commit", return_value="c" * 40),
        ):
            with self.assertRaises(ValueError):
                v.remote(commit, "b" * 64)


if __name__ == "__main__":
    unittest.main()

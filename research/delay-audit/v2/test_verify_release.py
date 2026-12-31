import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_release as v


class EditionTwoTests(unittest.TestCase):
    def test_exact_edition_one_archive_and_checksum_required(self):
        sums = f"{v.EVIDENCE_SHA}  evidence.zip\n".encode()
        trusted = hashlib.sha256(sums).hexdigest()
        self.assertEqual(v.check_sums(sums, trusted), v.EVIDENCE_SHA)
        changed = f"{'0' * 64}  evidence.zip\n".encode()
        with self.assertRaisesRegex(ValueError, "differs from edition 1"):
            v.check_sums(changed, hashlib.sha256(changed).hexdigest())
        with self.assertRaises(ValueError):
            v.check_sums(sums, '0' * 64)

    def test_replay_rejects_changed_archive_before_running(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / 'evidence.zip'
            archive.write_bytes(b'different archive')
            with patch.object(v, '_original_replay') as run:
                with self.assertRaisesRegex(ValueError, 'differs from edition 1'):
                    v.replay(archive)
                run.assert_not_called()

    def test_distinct_tag_and_prior_methods(self):
        self.assertEqual(v.base.TAG, 'paper-tc-2026-001-v2')
        self.assertEqual(v.base.HERE.name, 'v1')
        self.assertTrue(v.base.inventory())

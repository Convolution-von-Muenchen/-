"""Exercise integrity checks without downloading external data."""

import hashlib
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from manhattan.download import ensure_source


class SourceTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.record = dict(
            file="sample",
            url="https://example.org/sample",
            sha256=hashlib.sha256(b"data").hexdigest(),
        )

    @patch("manhattan.download.urlopen")
    def test_cache_is_checked_on_every_call(self, open_source):
        open_source.return_value = BytesIO(b"data")
        target = ensure_source(self.root, self.record)
        self.assertEqual(ensure_source(self.root, self.record).read_bytes(), b"data")
        target.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            ensure_source(self.root, self.record)
        open_source.assert_called_once()

    @patch("manhattan.download.urlopen")
    def test_corrupt_file_is_not_published(self, open_source):
        open_source.return_value = BytesIO(b"partial")
        with self.assertRaises(ValueError):
            ensure_source(self.root, self.record)
        self.assertEqual(list(self.root.iterdir()), [])

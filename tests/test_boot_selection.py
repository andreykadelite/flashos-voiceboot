"""Recovery of disposable boot requests without weakening action-time checks."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from catalog import Image
from selection import HEADER, SIZE, arm, cancel, environment, initialize


class PartialWriter:
    def __init__(self, stream, limit):
        self.stream, self.limit = stream, limit

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stream.close()

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def write(self, data):
        return self.stream.write(data[:self.limit])


class BootSelectionRecoveryTests(unittest.TestCase):
    def test_partial_writes_save_the_complete_request_in_place(self):
        for action in ('initialize', 'arm', 'cancel'):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / 'ventoy').mkdir()
                target = root / 'ventoy/flashos.env'
                target.write_bytes(environment('/iso/old.iso'))
                inode = target.stat().st_ino
                iso = root / 'iso/test.iso'
                iso.parent.mkdir()
                iso.write_bytes(b'test media')
                image = Image(iso, '/iso/test.iso', 'Test', iso.stat().st_size, True)
                original_open = Path.open
                def partial_open(path, *args, **kwargs):
                    stream = original_open(path, *args, **kwargs)
                    return PartialWriter(stream, 11) if path == target else stream
                with patch('selection.Path.open', new=partial_open):
                    if action == 'arm':
                        arm(root, image)
                    elif action == 'cancel':
                        cancel(root)
                    else:
                        initialize(root)
                self.assertEqual(target.stat().st_ino, inode)
                self.assertEqual(target.read_bytes(), environment(image.relative if action == 'arm' else ''))

    def test_zero_length_writes_fail_without_claiming_a_saved_request(self):
        for action in ('initialize', 'arm', 'cancel'):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / 'ventoy').mkdir()
                target = root / 'ventoy/flashos.env'
                previous = environment('/iso/old.iso')
                target.write_bytes(previous)
                iso = root / 'iso/test.iso'
                iso.parent.mkdir()
                iso.write_bytes(b'test media')
                image = Image(iso, '/iso/test.iso', 'Test', iso.stat().st_size, True)
                original_open = Path.open
                def stopped_open(path, *args, **kwargs):
                    stream = original_open(path, *args, **kwargs)
                    return PartialWriter(stream, 0) if path == target else stream
                with patch('selection.Path.open', new=stopped_open), self.assertRaises(OSError):
                    if action == 'arm':
                        arm(root, image)
                    elif action == 'cancel':
                        cancel(root)
                    else:
                        initialize(root)
                self.assertEqual(target.read_bytes(), previous)

    def test_startup_recovers_missing_truncated_and_oversized_state(self):
        for previous in (None, b'', b'bad', HEADER + b'x' * 2048):
            with self.subTest(previous=repr(previous)[:80]), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / 'ventoy').mkdir()
                target = root / 'ventoy/flashos.env'
                if previous is not None:
                    target.write_bytes(previous)
                initialize(root)
                self.assertEqual(target.read_bytes(), environment())
                iso = root / 'iso/test.iso'
                iso.parent.mkdir()
                iso.write_bytes(b'test media')
                image = Image(iso, '/iso/test.iso', 'Test', iso.stat().st_size, True)
                arm(root, image)
                self.assertEqual(target.read_bytes(), environment('/iso/test.iso'))

    def test_startup_creates_missing_state_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            initialize(root)
            self.assertEqual((root / 'ventoy/flashos.env').read_bytes(), environment())

    def test_request_and_cancellation_recheck_links_after_startup(self):
        for level in ('directory', 'file'):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                initialize(root)
                iso = root / 'iso/test.iso'
                iso.parent.mkdir()
                iso.write_bytes(b'ISO')
                image = Image(iso, '/iso/test.iso', 'Test', 3, True)
                original = root / 'ventoy'
                if level == 'file':
                    original /= 'flashos.env'
                other = original.rename(root / 'other')
                try:
                    original.symlink_to(other, target_is_directory=level == 'directory')
                except OSError:
                    self.skipTest('Host cannot create symlinks')
                with self.assertRaises(ValueError):
                    arm(root, image)
                with self.assertRaises(ValueError):
                    cancel(root)

    def test_startup_clears_pending_request_without_replacing_healthy_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'ventoy').mkdir()
            target = root / 'ventoy/flashos.env'
            target.write_bytes(environment('/iso/test.iso'))
            inode = target.stat().st_ino
            initialize(root)
            self.assertEqual(target.stat().st_ino, inode)
            self.assertEqual(target.stat().st_size, SIZE)
            self.assertEqual(target.read_bytes(), environment())

    def test_startup_does_not_follow_links_or_overwrite_directories(self):
        for linked in ('ventoy', 'file', 'directory'):
            with self.subTest(linked=linked), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                outside = root / 'unrelated'
                outside.mkdir()
                keep = outside / 'flashos.env'
                keep.write_bytes(b'unrelated data')
                try:
                    if linked == 'ventoy':
                        (root / 'ventoy').symlink_to(outside, target_is_directory=True)
                    else:
                        (root / 'ventoy').mkdir()
                        target = root / 'ventoy/flashos.env'
                        if linked == 'file':
                            target.symlink_to(keep)
                        else:
                            target.mkdir()
                except OSError:
                    self.skipTest('Host cannot create symlinks')
                with self.assertRaises(ValueError):
                    initialize(root)
                self.assertEqual(keep.read_bytes(), b'unrelated data')

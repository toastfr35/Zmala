"""Offline TV runtime and removable storage image checks."""
import io
from pathlib import Path
import tempfile
import unittest

from zmala_images import application_provision, television


class TelevisionImageTests(unittest.TestCase):
    def test_non_tv_images_do_not_fetch_or_install_media(self):
        records = {}
        television.retain(records, opener=self.fail)
        self.assertEqual(records, {})
        self.assertNotIn('ZMALA_TV', television.install(None, records, self.fail))
        with self.assertRaises(ValueError):
            television.retain(records, '1234-ABCD', self.fail)

    def test_bad_download_and_missing_offline_runtime_fail_closed(self):
        records = {television.MEDIA: (b'', False)}
        with self.assertRaisesRegex(ValueError, 'digest'):
            television.retain(records, opener=lambda *args, **kwargs: io.BytesIO(b'wrong'))
        with self.assertRaisesRegex(ValueError, 'digest'):
            television.install(None, records, self.fail)

    def test_modules_must_match_the_target_kernel(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in television.MODULES:
                (root/(name+'.ko.xz')).touch()
            television.check_modules(root)
            (root/'si2168.ko.xz').unlink()
            with self.assertRaisesRegex(ValueError, 'si2168'):
                television.check_modules(root)

    def test_recording_mount_uses_only_the_selected_volume(self):
        for invalid in ('', '../', '1234-ABCD\\n', 'DEAD-BEEF/'):
            with self.assertRaises(ValueError):
                television.recording_uuid(invalid)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            television.install_mount(root, '1234-ABCD', application_provision.put)
            self.assertTrue((root/'mnt/zmalausb').is_dir())
            unit = (root/'etc/systemd/system/mnt-zmalausb.mount').read_text()
            self.assertIn('/dev/disk/by-uuid/1234-ABCD', unit)
            self.assertIn('nosuid,nodev,noexec', unit)
            self.assertIn(r'1234\x2dABCD.device', unit)
            rule = (root/'etc/udev/rules.d/99-zmala-recordings.rules').read_text()
            self.assertIn('1234-ABCD', rule)
            self.assertIn('mnt-zmalausb.mount', rule)

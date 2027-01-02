"""Astrid wheels are optional at intake and mandatory for offline voice support."""
import hashlib
import io
from unittest import TestCase, mock
from zipfile import ZipFile

from zmala_images import astrid


class AstridImageTests(TestCase):
    def test_older_terminals_and_server_images_need_no_wheels(self):
        records = {}
        astrid.retain(records, self.fail)
        astrid.install(None, records, self.fail)
        self.assertEqual(records, {})

    def test_bad_download_and_missing_offline_wheel_are_rejected(self):
        records = {astrid.SESSION: (b'', False)}
        with self.assertRaisesRegex(ValueError, 'Astrid dependency'):
            astrid.retain(records, lambda *args, **kwargs: io.BytesIO(b'wrong'))
        with self.assertRaisesRegex(ValueError, 'Astrid dependency'):
            astrid.install(None, records, self.fail)

    def test_preserve_native_library_paths_and_recheck_offline_hash(self):
        stream = io.BytesIO()
        with ZipFile(stream, 'w') as archive:
            archive.writestr('scipy.libs/libexample.so', b'native')
        body = stream.getvalue()
        name = 'astrid-runtime/demo.whl'
        pins = {name: ('example', len(body), hashlib.sha256(body).hexdigest())}
        records = {astrid.SESSION: (b'', False)}
        put = mock.Mock()
        with mock.patch.object(astrid, 'WHEELS', pins):
            astrid.retain(records, lambda *args, **kwargs: io.BytesIO(body))
            astrid.install(None, records, put)
            put.assert_called_once_with(None, 'usr/local/lib/python3.13/dist-packages/scipy.libs/libexample.so',
                                        b'native')
            records[name] = (bytes(len(body)), False)
            with self.assertRaisesRegex(ValueError, 'Astrid dependency'):
                astrid.install(None, records, self.fail)

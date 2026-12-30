import subprocess
import tempfile
import unittest
from pathlib import Path

from zmala_images.application_provision import install_combined_activation


class CombinedActivationTest(unittest.TestCase):
    def test_server_start_is_conditional_and_only_fixed_command_is_delegated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            install_combined_activation(root)
            policy = root / 'etc/systemd/system/zmalacall-server.service.d/activation.conf'
            self.assertIn('ConditionPathExists=/etc/zmalacall/operator/terminal/server-active', policy.read_text())
            sudo = root / 'etc/sudoers.d/zmala-activate-server'
            self.assertIn('/usr/local/libexec/zmala-activate-server ""', sudo.read_text())
            self.assertFalse((root / 'etc/zmalacall/operator/terminal/server-active').exists())

    def test_only_reset_clears_local_password_after_successful_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            install_combined_activation(root)
            helper = root / 'usr/local/libexec/zmala-stop-server'
            policy = (root / 'etc/sudoers.d/zmala-activate-server').read_text()
            for action in ('deactivate', 'reset'):
                self.assertIn(f'/usr/local/libexec/zmala-stop-server {action}', policy)
            # Exercise the generated shell only against fixture paths and fake services.
            script = helper.read_text().replace('/etc/zmalacall/operator/terminal/', './')
            script = script.replace('/var/lib/zmalacall-server/', './')
            script = script.replace('/usr/sbin/runuser -u zmalaserver -- ', '')
            script = script.replace('systemctl stop zmalacall-server.service', 'test -e can-stop')
            self.assertNotIn('systemctl', script)
            self.assertNotIn('/var/lib/', script)
            self.assertNotIn('/etc/', script)

            def invoke(*args):
                return subprocess.run(['sh', '-c', script, 'helper', *args], cwd=root).returncode

            marker = root / 'server-active'
            marker.touch()
            password = root / 'admin-password.json'
            password.write_text('old')
            accounts = root / 'server.json'
            accounts.write_text('preserve')
            self.assertNotEqual(invoke('reset', 'extra'), 0)
            self.assertNotEqual(invoke('unknown'), 0)
            self.assertTrue(marker.exists())
            self.assertNotEqual(invoke('reset'), 0)
            self.assertTrue(password.exists())
            (root / 'can-stop').touch()
            marker.touch()
            self.assertEqual(invoke('deactivate'), 0)
            self.assertFalse(marker.exists())
            self.assertTrue(password.exists())
            marker.touch()
            self.assertEqual(invoke('reset'), 0)
            self.assertFalse(marker.exists())
            self.assertFalse(password.exists())
            self.assertEqual(invoke('reset'), 0)
            self.assertEqual(accounts.read_text(), 'preserve')

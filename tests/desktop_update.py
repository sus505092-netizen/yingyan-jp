"""Windows desktop upgrade checks using temporary programs, shortcuts and a memory registry."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'tools/update-desktop.ps1'
PS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
. $env:DEPLOY_SCRIPT
$installed = Join-Path $env:CASE_HOME 'live'
$staging = Join-Path $env:CASE_HOME 'backup'
$desktop = Join-Path $env:CASE_HOME 'desktop'
$menu = Join-Path $env:CASE_HOME 'menu'
$script:state = @{DisplayName='old';DisplayVersion='3.0.4';UninstallString="$installed\Uninstall.exe"}
function Get-ItemProperty($LiteralPath) { return [PSCustomObject]$script:state }
function Set-ItemProperty($LiteralPath,$Name,$Value) {
    if ($LiteralPath -ne 'test') { throw 'unexpected registry key' }
    $script:state[$Name] = $Value
    if ($env:CASE_NAME -eq 'rollback' -and $Name -eq 'DisplayVersion' -and $Value -eq '3.0.5') {
        throw 'registration failed'
    }
}
if ($env:CASE_NAME -eq 'busy') { Assert-WorkstationIdle $env:BUSY_ROOT; throw 'missed running app' }
$w = New-Object -ComObject WScript.Shell
$oldLink = $w.CreateShortcut((Join-Path $menu $env:LINK_NAME))
$oldLink.TargetPath = "$installed\YingyanJP.exe"
$oldLink.Description = 'prior'
$oldLink.Save()
if ($env:CASE_NAME -eq 'repeat') {
    Copy-Item -LiteralPath $oldLink.FullName -Destination (Join-Path $desktop $env:LINK_NAME)
}
try {
    Install-DesktopBuild $installed $staging $desktop $menu 'test'
} finally {
    $script:state.DisplayVersion | Set-Content (Join-Path $env:CASE_HOME 'version') -Encoding ascii
    $w.CreateShortcut((Join-Path $menu $env:LINK_NAME)).Description |
        Set-Content (Join-Path $env:CASE_HOME 'description') -Encoding utf8
}
"""


@unittest.skipUnless(os.name == 'nt', 'Windows shortcuts required')
class DesktopUpdate(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        for folder in ['desktop', 'menu', 'backup']:
            (self.root / folder).mkdir()
        self.link = 'Codex工作台（启动）.lnk'
        self.setup = self.root / 'desktop/Codex工作台（安装包）.exe'
        self.legacy = self.root / 'desktop/Codex工作台_3.0.5.exe'
        for folder, version in [('live', '3.0.4'), ('backup/Extracted', '3.0.5')]:
            base = self.root / folder
            app = base / 'resources/app'
            app.mkdir(parents=True)
            (app / 'package.json').write_text(json.dumps(dict(name='yingyan-jp3', version=version)))
            (app / 'dragon.ico').write_bytes(b'icon')
            (base / 'YingyanJP.exe').write_text(version)
        self.legacy.write_bytes(b'test')
        (self.root / 'backup/installer.exe').write_bytes(b'test')
        (self.root / 'backup/verified.json').write_text(json.dumps(dict(
            smoke='passed', version='3.0.5', sha256=hashlib.sha256(b'test').hexdigest())))

    def run_case(self, name, ok=False):
        result = subprocess.run(['pwsh.exe', '-NoProfile', '-NonInteractive', '-Command', PS],
                                env=dict(os.environ, DEPLOY_SCRIPT=str(SCRIPT), CASE_HOME=str(self.root),
                                         CASE_NAME=name, LINK_NAME=self.link, BUSY_ROOT=str(Path(sys.executable).parent)),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=40,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(result.returncode == 0, ok, result.stdout)
        version = '3.0.5' if ok else '3.0.4'
        self.assertEqual((self.root / 'live/YingyanJP.exe').read_text(), version)
        if name != 'busy':
            self.assertTrue((self.root / 'version').is_file(), result.stdout)
            self.assertEqual((self.root / 'version').read_text().strip(), version)
            self.assertIn(version if ok else 'prior', (self.root / 'description').read_text('utf-8-sig'))
        self.assertEqual((self.root / 'desktop' / self.link).exists(), ok)
        self.assertEqual(self.legacy.exists(), not ok)
        return result.stdout

    def test_switch(self):
        self.run_case('switch', True)
        self.assertEqual(self.setup.read_bytes(), b'test')
        self.assertEqual((self.root / 'backup/application/YingyanJP.exe').read_text(), '3.0.4')

    def test_busy(self):
        self.assertIn('工作台仍在运行'.encode(), self.run_case('busy'))

    def test_registration_failure_restores_program_links_and_installer(self):
        self.assertIn(b'registration failed', self.run_case('rollback'))
        self.assertFalse(self.setup.exists())

    def test_damaged_installer(self):
        (self.root / 'backup/installer.exe').write_bytes(b'bad')
        self.run_case('bad')

    def test_portable(self):
        (self.root / 'live/portable.flag').touch()
        self.run_case('portable')

    def test_unrelated_installer(self):
        self.setup.write_bytes(b'unrelated')
        self.run_case('other')
        self.assertEqual(self.setup.read_bytes(), b'unrelated')

    def test_no_downgrade(self):
        manifest = self.root / 'live/resources/app/package.json'
        manifest.write_text(json.dumps(dict(name='yingyan-jp3', version='3.1.0')))
        self.assertIn('安装路径、版本或构建记录不匹配'.encode(), self.run_case('downgrade'))

    @unittest.skipUnless(os.environ.get('JP_TEST_INSTALLER'), 'Optional verified NSIS build')
    def test_repeat_update(self):
        # Only use a private copy. Updating again must reuse both desktop paths.
        shutil.copyfile(os.environ['JP_TEST_INSTALLER'], self.setup)
        self.run_case('repeat', True)
        with (self.root / 'backup/previous-installer.exe').open('rb') as prior, \
                open(os.environ['JP_TEST_INSTALLER'], 'rb') as original:
            self.assertEqual(hashlib.file_digest(prior, 'sha256').digest(),
                             hashlib.file_digest(original, 'sha256').digest())
        self.assertEqual({p.name for p in (self.root / 'desktop').iterdir()},
                         {self.link, self.setup.name})


if __name__ == '__main__':
    unittest.main(verbosity=2)

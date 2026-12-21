import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from daily import Daily, target, digest


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root/'state'
        self.p = self.root/'01 Places/Café.md'
        self.p.parent.mkdir()
        self.status('Done')
        self.fr = self.root/'12 French/1. Café.fr.md'
        self.fr.parent.mkdir()
        self.fr.write_text('Ancien')
        self.d = Daily(self.root, self.home)

    def status(self, status, body='Texto'):
        self.p.write_text(f'---\nstatus: {status}\n---\n{body}')

    def transition(self):
        self.status('draft')
        self.d.tick(1)
        self.status('Done')
        self.d.tick(2)


class Stable(Fixture):
    def test_existing(self):
        self.d.tick(0)
        self.status('Done','Nuevo')
        Daily(self.root,self.home).tick(10)
        self.assertNotIn('job', next(iter(Daily(self.root,self.home).notes.values())))
        self.assertEqual(target(self.root,'Cafe\u0301'), self.fr)

    def test_restart_and_failure(self):
        self.transition()
        def fake(cmd, **kw):
            if '--output' in cmd:
                Path(cmd[-1]).write_text('Nouveau')
            else:
                raise RuntimeError()
        with patch('daily.subprocess.run',side_effect=fake) as run:
            self.d.tick(9)
            with self.assertLogs(level="ERROR"):
                Daily(self.root,self.home).tick(10)
            self.assertEqual(sum('--output' in c.args[0] for c in run.call_args_list),1)
        self.assertEqual(self.fr.read_text(),'Nouveau')
        self.assertEqual((self.home/'versions'/digest(b'Ancien')/self.fr.name).read_text(),'Ancien')

    def test_rename_does_not_retranslate(self):
        self.d.scan(0)
        self.p.rename(self.p.with_name('Renamed.md'))
        self.d.scan(2)
        row = self.d.notes['01 Places/Renamed.md']
        self.assertNotIn('job', row)
        self.assertIn('renamed_from', row)

    def test_recover_interrupted_commit(self):
        import daily
        self.transition()
        def write(path, data):
            if path == self.fr:
                raise OSError('interrupted')
            real_write(path, data)
        real_write = daily.atomic
        def fake(cmd, **kw):
            Path(cmd[-1]).write_text('Nouveau')
        with self.assertLogs(level='ERROR'), patch('daily.atomic', side_effect=write), patch(
                'daily.subprocess.run', side_effect=fake):
            self.d.tick(9)
        with patch('daily.subprocess.run') as inference:
            Daily(self.root,self.home).tick(12)
            inference.assert_not_called()
        self.assertEqual(self.fr.read_text(), 'Nouveau')

    def test_observe_transition_during_inference(self):
        import time
        self.transition()
        def fake(cmd, **kw):
            self.status('Draft')
            time.sleep(1.4)
            self.status('Done')
            Path(cmd[-1]).write_text('Obsolète')
        with self.assertLogs(level='ERROR'), patch('daily.subprocess.run', side_effect=fake):
            self.d.tick(9)
        self.assertEqual(self.fr.read_text(), 'Ancien')
        self.assertEqual(next(iter(self.d.notes.values()))['status'], 'draft')

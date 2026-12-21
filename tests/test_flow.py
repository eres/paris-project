from pathlib import Path
from unittest.mock import patch
import os
from daily import Daily
from test_daily import Fixture
from variants import archive, fingerprints


class Flow(Fixture):
    def test_archive_both_variants(self):
        extra = self.fr.with_name('Café.fr.md')
        extra.write_text('Autre')
        archive(self.root,self.home,fingerprints(self.root))
        self.assertEqual(self.fr.read_text(),'Ancien')
        self.assertEqual((self.root/'08 Archive/Variantes FR'/extra.name).read_text(),'Autre')

    def test_publish_after_restart(self):
        self.transition()
        def fake(cmd, **kw):
            Path(cmd[-1]).write_text('---\nstatus: Done\n---\nNouveau')
        with patch('daily.subprocess.run',side_effect=fake):
            self.d.tick(9)
        with patch.dict(os.environ, NOTRE_PARIS_PARENT='notes'), patch('daily.Notion') as api:
            Daily(self.root,self.home).tick(10)
            self.assertEqual(api.return_value.sync.call_args.args[:3],('Café','Nouveau','Ancien'))
            Daily(self.root,self.home).tick(11)
            api.return_value.sync.assert_called_once()

    def test_race(self):
        self.transition()
        def fake(cmd,**kw):
            self.status('draft')
            Path(cmd[-1]).write_text('Nouveau')
        with self.assertLogs(level='ERROR'),patch('daily.subprocess.run',side_effect=fake):
            self.d.tick(9)
        self.assertEqual(self.fr.read_text(),'Ancien')

    def test_map_retry_without_translation(self):
        self.d.scan(0)
        with self.assertLogs(level='ERROR'),patch('daily.subprocess.run',side_effect=RuntimeError()):
            self.d.tick(6)
        with patch('daily.subprocess.run') as run:
            Daily(self.root,self.home).tick(7)
            self.assertEqual(Path(run.call_args.args[0][1]).name,'atlas.py')

    def test_unverified_variants_stay_put(self):
        from variants import fingerprints
        extra = self.fr.with_name('Café.fr.md')
        extra.write_text('Autre')
        approved = fingerprints(self.root)
        extra.write_text('Édition')
        archive(self.root,self.home,approved)
        self.assertEqual(extra.read_text(),'Édition')

from test_daily import Fixture
from atlas import render


class Graph(Fixture):
    def test_links_and_evidence(self):
        self.status('Done','Una ventana. La luz.')
        q = self.p.with_name('Otra.md')
        q.write_text('---\nstatus: Done\n---\nOtra ventana.')
        out = self.root/'10 Literary Map/Vasos'
        original = self.p.read_bytes()
        render(self.root,out)
        theme = out/'Luz y ventanas.md'
        self.assertIn('[[01 Places/Otra|Otra]]', theme.read_text())
        self.assertIn('Línea 4',theme.read_text())
        self.assertEqual(original,self.p.read_bytes())
        self.status('draft')
        render(self.root,out)
        self.assertFalse(theme.exists())

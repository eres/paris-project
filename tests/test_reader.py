from test_daily import Fixture
from reader import rows, echoes


class Reader(Fixture):
    def test_quotes(self):
        self.status('done','El brillo de la calle.')
        q = self.p.with_name('A.md')
        q.write_text('---\nstatus: Done\n---\nVer el brillo de la calle.')
        result = list(echoes(rows(self.root),5))
        self.assertEqual(result[0]['phrase'],'el brillo de la calle')
        for row in result[0]['sources']:
            self.assertIn(row['quote'],(self.root/row['note']).read_text().splitlines()[row['line']-1])
        self.status('draft')
        self.assertFalse(list(echoes(rows(self.root),5)))

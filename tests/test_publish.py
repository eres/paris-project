import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from unittest.mock import Mock
from publish import Notion, body


class Publish(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch('publish.Path.home', return_value=Path(tmp.name)))
        self.language = self.enterContext(patch('publish.subprocess.run'))
        self.api = Notion.__new__(Notion)
        self.api.parent = 'notes'
        self.api.children = Mock(return_value=[('abc','11. Cafe\u0301')])
        self.api.request = Mock(return_value={'id':'new'})
        self.api.read = Mock(return_value='Texte')

    def test_append_and_no_yaml(self):
        data = body(b'\n---\nstatus: Done\n---\nTexte')
        self.api.sync('Paris', data, None, {}, Mock())
        payload = self.api.request.call_args.args[1]
        self.assertEqual(payload['markdown'],'Texte')
        self.assertEqual(payload['properties']['title']['title'][0]['text']['content'],'12. Paris')

    def test_update_then_retry(self):
        self.api.read.side_effect = ['Avant','Texte','Texte']
        row = {}
        for _ in range(2):
            self.api.sync('Café','Texte','Avant',row,Mock())
        self.assertEqual(row['page'],'abc')
        self.api.request.assert_called_once()
        self.assertEqual(self.api.request.call_args.args[-1],'PATCH')

    def test_conflicts(self):
        for title,row in [('Café',{}),('Paris',{'creating':'12. Paris'}),('Paris',{'page':'abc'})]:
            with self.assertRaises(ValueError):
                self.api.sync(title,'Autre','Avant' if title=='Café' else None,row,Mock())
        self.api.request.assert_not_called()

    def test_renumbering_and_metadata_blocked(self):
        with self.assertRaises(ValueError):
            self.api.sync('Café','Texte',None,{'page':'abc','number':12},Mock())
        with self.assertRaises(ValueError):
            self.api.sync('Paris','status: Done',None,{},Mock())
        self.api.request.assert_not_called()

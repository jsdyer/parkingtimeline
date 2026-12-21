import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from capture import AREA, interpret, registry
from build import language_page, metadata


def load(file):
    return json.loads((ROOT / file).read_text())


class InventoryTests(unittest.TestCase):
    def test_launch_edition(self):
        data = load('web/editions/2026-12-21.json')
        self.assertEqual(data['area'], AREA)
        self.assertEqual(len(data['poles']), 7721)
        panels = [record for p in data['poles'] for record in p[5]]
        self.assertEqual(len(panels), 12754)
        self.assertEqual(len({i for _, _, i in panels}), len(panels))
        self.assertEqual(sum(bool(data['codes'][c]['rule']) for c, _, _ in panels), 11076)
        self.assertEqual(sum(bool(c['rule']) for c in data['codes'].values()), 184)
        for p in data['poles']:
            self.assertTrue(all(-1 <= i < len(data['names']) for i in p[3:5]))
        for source in data['sources'].values():
            self.assertRegex(source['sha256'], '^[a-f0-9]{64}$')

    def test_latest_rules_require_exact_approval(self):
        latest = load('web/settings.json')['editions'][0]
        data = load(f'web/editions/{latest}.json')
        approved = load('scripts/checked.json')
        for code, sign in data['codes'].items():
            if sign['rule'] is None:
                self.assertNotIn(code, approved)
                continue
            self.assertEqual(approved[code], sign)
            self.assertEqual(interpret(code, sign['label']), sign['rule'])
        self.assertIsNone(interpret('SD-NEW',r'\P 8h-9h MERCREDI EXCEPTE TAXI'))
        self.assertIsNone(interpret('SU-JD-A',r'\P 8h-9h60 MERCREDI'))
        self.assertIsNone(interpret('PV-QG',r'P 15 MIN GARDERIE SEULEMENT'))

    def test_manual_signs_remain_and_changed_labels_block_import(self):
        row = dict(NOM_ARROND=AREA,DESCRIPTION_REP='Réel',PAS_SUR_RUE='',DESCRIPTION_RAC='',
                   POTEAU_ID_POT=42,PANNEAU_ID_PAN=2001,Longitude=-73.59,Latitude=45.53,
                   CODE_RPA='NEW',DESCRIPTION_RPA='Sign to review',POSITION_POP=3,FLECHE_PAN=0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'signs.csv'

            def write(rows):
                with path.open('w',newline='',encoding='utf-8-sig') as handle:
                    writer = csv.DictWriter(handle,fieldnames=row.keys())
                    writer.writeheader()
                    writer.writerows(rows)

            write([row,dict(row,DESCRIPTION_REP='Projet'),dict(row,PAS_SUR_RUE='O'),
                   dict(row,DESCRIPTION_RAC='Enlever'),dict(row,NOM_ARROND='Other')])
            codes,poles = registry(path,lambda *_: (1,2),{})
            self.assertEqual(len(poles),1)
            self.assertEqual(poles[0][5],[('NEW',0,2001)])
            self.assertIsNone(codes['NEW']['rule'])
            with self.assertRaisesRegex(ValueError,'changed wording'):
                registry(path,lambda *_: (1,2),{'NEW':dict(label='Old text',rule={})})
            write([row,row])
            with self.assertRaisesRegex(ValueError,'Duplicate'):
                registry(path,lambda *_: (1,2),{})

    def test_canonical_localized_pages_and_real_metadata(self):
        raw = (ROOT/'web/index.html').read_text()
        for fr in (True,False):
            out = language_page(raw,metadata(),'2026-12-21',fr)
            self.assertNotIn('[[',out)
            self.assertEqual(out.count('rel="alternate" hreflang='),2)
            canonical = 'https://coolcode.ca/parkingtimeline/' + ('fr/' if fr else '')
            self.assertIn(f'rel="canonical" href="{canonical}"',out)
            graph = json.loads(re.search(r'application/ld\+json">(.*?)</script>',out).group(1))['@graph']
            dataset, = [d for d in graph if d['@type']=='Dataset']
            self.assertTrue(dataset['distribution']['contentUrl'].endswith('/editions/2026-12-21.json'))

    def test_reader_files_match_the_pinned_distributions(self):
        lens = ROOT/'web/cc-lens'
        for line in (lens/'checksums.txt').read_text().splitlines():
            expected,name = line.split()
            self.assertEqual(sha256((lens/name).read_bytes()).hexdigest(),expected)

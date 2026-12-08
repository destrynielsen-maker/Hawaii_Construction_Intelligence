from datetime import date, datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import collect


class MultiIssuerTests(unittest.TestCase):
    def test_issuer_failure_keeps_retained_history_health_and_rss(self):
        config = json.loads(Path('source.json').read_text(encoding='utf-8'))
        sources = [dict(source, controls=[]) for source in collect.configured_sources(config)]
        config = dict(sources[0], additional_sources=sources[1:])
        issue = date(2026, 12, 3)
        rows = {}
        for source in sources:
            raw = {column: None for column in source['fields'].values()}
            raw[source['classification_field']] = None
            raw.update({source['id_field']: 'P-1', source['date_field']: issue.isoformat()})
            record = collect.normalize(source, source['source_url'], raw, issue)
            rows[source['issuer']] = {record['key']: record}

        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            data, public = base / 'data', base / 'public'
            data.mkdir()
            original = datetime(2026, 12, 4, 16, tzinfo=timezone.utc)
            previous = collect.make_health(sources[0], {}, rows[sources[0]['issuer']], {}, issue, issue, original.isoformat(), None)
            collect.dump_json(data / 'source-health.json', previous)

            with patch('collect.pull', side_effect=lambda source, *_: rows[source['issuer']]):
                initial = collect.run(config, data, public, issue, True, original)
            self.assertEqual([source['retained_count'] for source in initial['sources']], [1, 1])
            snapshot = collect.load_json(data / 'permits.json', {})['permits']
            first_guids = [item.text for item in ET.parse(public / 'feeds/new-construction.xml').findall('./channel/item/guid')]

            def collect_with_failure(source, *_):
                if source['issuer'] == 'Maui County':
                    raise RuntimeError('source unavailable')
                return rows[source['issuer']]

            follow_up = datetime(2026, 12, 5, 16, tzinfo=timezone.utc)
            with patch('collect.pull', side_effect=collect_with_failure):
                second = collect.run(config, data, public, issue, False, follow_up)
            self.assertEqual([source['status'] for source in second['sources']], ['successful', 'failed'])
            self.assertEqual(second['sources'][1]['last_successful_refresh'], original.isoformat())
            self.assertEqual(second['sources'][1]['latest_official_record_date'], issue.isoformat())
            current = collect.load_json(data / 'permits.json', {})['permits']
            self.assertEqual([record for record in current if record['issuer'] == 'Maui County'],
                             [record for record in snapshot if record['issuer'] == 'Maui County'])
            second_guids = [item.text for item in ET.parse(public / 'feeds/new-construction.xml').findall('./channel/item/guid')]
            self.assertEqual(first_guids, second_guids)
            self.assertEqual(len(second_guids), 2)


if __name__ == '__main__':
    unittest.main()

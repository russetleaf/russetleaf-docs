#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for rl_cross_review/schema.py and the two schema files."""
import json
import unittest

import rl_cross_review_helpers  # noqa: F401  (puts tools/ on the path)
from rl_cross_review import schema


def document(**changes):
    value = {
        'schema': 'rl-cross-review/v1', 'run_id': '0199a213-81c0-4800-8aa1-bbab2a035a53',
        'started_at': '2027-01-01T12:00:00Z', 'finished_at': '2027-01-01T12:01:00Z',
        'repo': 'russetleaf/russetleaf-docs', 'base': 'a' * 40, 'head': 'b' * 40,
        'class': {'production': True, 'kind': 'code', 'source': 'paths', 'reasons': []},
        'tier': 'standard', 'outcome': 'reviewed', 'skip_reason': None, 'provider': 'openai',
        'adapter': 'codex', 'model': 'gpt-6.2-sol', 'model_confirmed': True,
        'model_answered': 'gpt-6.2-sol', 'model_family': 'openai', 'fallback': False,
        'tokens': {'input': 10, 'cached_input': 0, 'cache_write_input': None, 'output': 5,
                   'reasoning': None},
        'credits': None, 'cost_usd': None, 'cost_source': 'unknown',
        'findings': [{'id': 'F1', 'file': 'a.py', 'start_line': 1, 'end_line': 2,
                      'severity': 'low', 'category': 'style', 'claim': 'x',
                      'quotes': [{'text': 't', 'url': 'a.py:1'}], 'grounded': True}],
        'coverage': {'files_not_reviewed': [], 'chunks_failed': []}, 'notices': [],
    }
    value.update(changes)
    return value


def objects(node):
    """Yield every subschema of type object in a schema."""
    if isinstance(node, dict):
        types = node.get('type')
        if types == 'object' or (isinstance(types, list) and 'object' in types):
            yield node
        for value in node.values():
            yield from objects(value)
    elif isinstance(node, list):
        for value in node:
            yield from objects(value)


class SchemaFiles(unittest.TestCase):
    def test_both_load_with_only_supported_keywords(self):
        schema.load(schema.FINDINGS_SCHEMA)
        schema.load(schema.ANSWER_SCHEMA)

    def test_findings_schema_holds_the_spec_fields(self):
        props = schema.load(schema.FINDINGS_SCHEMA)['properties']
        for name in ('model_answered', 'model_family', 'fallback', 'model_confirmed',
                     'outcome', 'coverage', 'cost_source', 'credits', 'tokens'):
            self.assertIn(name, props)
        self.assertEqual(props['schema']['const'], 'rl-cross-review/v1')

    def test_answer_schema_is_in_strict_form(self):
        for node in objects(schema.load(schema.ANSWER_SCHEMA)):
            self.assertIs(node['additionalProperties'], False)
            self.assertEqual(sorted(node['required']), sorted(node['properties']))

    def test_answer_finding_matches_the_document_finding(self):
        answer = schema.load(schema.ANSWER_SCHEMA)['properties']['findings']['items']
        finding = schema.load(schema.FINDINGS_SCHEMA)['$defs']['finding']
        for name, spec in answer['properties'].items():
            self.assertIn(name, finding['properties'])
            if 'enum' in spec:
                self.assertEqual(spec['enum'], finding['properties'][name]['enum'])
        self.assertEqual(set(finding['properties']) - set(answer['properties']),
                         {'id', 'grounded'})

    def test_every_file_carries_the_license(self):
        for path in (schema.FINDINGS_SCHEMA, schema.ANSWER_SCHEMA):
            comment = json.loads(path.read_text())['$comment']
            self.assertIn('GNU General Public License v3.0', comment)


class Validate(unittest.TestCase):
    def test_a_valid_document(self):
        self.assertEqual(schema.validate_document(document()), [])

    def test_wrong_outcome_missing_field_and_extra_field(self):
        broken = document(outcome='approved', extra=1)
        del broken['notices']
        found = ' '.join(schema.validate_document(broken))
        self.assertIn("'approved' is not one of", found)
        self.assertIn('missing notices', found)
        self.assertIn('unexpected property extra', found)

    def test_a_boolean_is_not_an_integer(self):
        broken = document(tokens={'input': True, 'cached_input': 0, 'output': 0,
                                  'reasoning': 0})
        self.assertTrue(schema.validate_document(broken))

    def test_bad_time_and_line(self):
        finding = dict(document()['findings'][0], start_line=0)
        found = schema.validate_document(document(started_at='yesterday', findings=[finding]))
        self.assertEqual(len(found), 2)

    def test_answer_validation(self):
        self.assertEqual(schema.validate_answer({'findings': [], 'files_not_reviewed': []}), [])
        self.assertTrue(schema.validate_answer('not an object'))
        self.assertTrue(schema.validate_answer({'findings': [{'file': 'a'}],
                                                'files_not_reviewed': []}))

    def test_unsupported_keyword_is_refused(self):
        with self.assertRaises(schema.SchemaError):
            schema.check_keywords({'type': 'object', 'oneOf': []})
        with self.assertRaises(schema.SchemaError):
            schema.check_keywords({'type': 'object', 'additionalProperties': True})


if __name__ == '__main__':
    unittest.main()

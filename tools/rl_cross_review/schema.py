# This program is licensed under the terms of the GNU General Public License v3.0.
"""The findings schemas and a validator for the JSON Schema keywords they use.

The standard library has no JSON Schema validator, and `/usr/bin/python3` in CI has no
third-party packages, so this module validates the subset the two schema files use and refuses
a schema that uses any other keyword (so a keyword added to a schema cannot be silently
ignored): `type` (a name or a list of names), `enum`, `const`, `required`, `properties`,
`additionalProperties` (false only), `items`, `minimum`, `minLength`, `pattern` and `$ref` to
`#/$defs/<name>`. `$comment`, `$schema`, `$id` and `$defs` are read as annotations.

  - schema/findings-v1.json: the document `rl-cross-review` prints and writes, `rl-cross-review/v1`;
  - schema/answer-v1.json: the part the model writes, passed to the model where the adapter
    allows (`codex exec --output-schema`, the HTTP adapter's `response_format`).
"""
import json
import re
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parent / 'schema'
FINDINGS_SCHEMA = SCHEMA_DIR / 'findings-v1.json'
ANSWER_SCHEMA = SCHEMA_DIR / 'answer-v1.json'

ANNOTATIONS = {'$comment', '$schema', '$id', '$defs'}
KEYWORDS = {'type', 'enum', 'const', 'required', 'properties', 'additionalProperties', 'items',
            'minimum', 'minLength', 'pattern', '$ref'} | ANNOTATIONS
TYPES = {
    'object': lambda v: isinstance(v, dict),
    'array': lambda v: isinstance(v, list),
    'string': lambda v: isinstance(v, str),
    'integer': lambda v: isinstance(v, int) and not isinstance(v, bool),
    'number': lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    'boolean': lambda v: isinstance(v, bool),
    'null': lambda v: v is None,
}


class SchemaError(Exception):
    """A schema that uses a keyword or form this validator does not support."""


def load(path):
    """Return the schema at `path`, checked for unsupported keywords."""
    schema = json.loads(Path(path).read_text(encoding='utf-8'))
    check_keywords(schema)
    return schema


def check_keywords(node, where='#'):
    """Raise SchemaError if any subschema uses a keyword outside KEYWORDS."""
    if not isinstance(node, dict):
        raise SchemaError(f'{where} is not a schema object')
    unknown = set(node) - KEYWORDS
    if unknown:
        raise SchemaError(f'{where} uses unsupported keywords: {", ".join(sorted(unknown))}')
    if node.get('additionalProperties', False) is not False:
        raise SchemaError(f'{where}: only additionalProperties false is supported')
    for name, sub in node.get('properties', {}).items():
        check_keywords(sub, f'{where}/properties/{name}')
    if 'items' in node:
        check_keywords(node['items'], f'{where}/items')
    for name, sub in node.get('$defs', {}).items():
        check_keywords(sub, f'{where}/$defs/{name}')


def errors(value, schema, root=None, where='$'):
    """Return a list of messages, one for each place `value` breaks `schema` (empty if valid)."""
    root = schema if root is None else root
    if '$ref' in schema:
        ref = schema['$ref']
        if not ref.startswith('#/$defs/'):
            raise SchemaError(f'unsupported $ref {ref}')
        return errors(value, root['$defs'][ref[len('#/$defs/'):]], root, where)
    found = []
    if 'type' in schema:
        names = schema['type'] if isinstance(schema['type'], list) else [schema['type']]
        if not any(TYPES[name](value) for name in names):
            return [f'{where}: expected {" or ".join(names)}']
    if 'const' in schema and value != schema['const']:
        found.append(f'{where}: must be {schema["const"]!r}')
    if 'enum' in schema and value not in schema['enum']:
        found.append(f'{where}: {value!r} is not one of {schema["enum"]}')
    if isinstance(value, str):
        if len(value) < schema.get('minLength', 0):
            found.append(f'{where}: shorter than {schema["minLength"]}')
        if 'pattern' in schema and not re.search(schema['pattern'], value):
            found.append(f'{where}: does not match {schema["pattern"]}')
    if TYPES['number'](value) and 'minimum' in schema and value < schema['minimum']:
        found.append(f'{where}: below {schema["minimum"]}')
    if isinstance(value, dict):
        for name in schema.get('required', []):
            if name not in value:
                found.append(f'{where}: missing {name}')
        properties = schema.get('properties', {})
        for name, item in value.items():
            if name in properties:
                found.extend(errors(item, properties[name], root, f'{where}.{name}'))
            elif 'additionalProperties' in schema:
                found.append(f'{where}: unexpected property {name}')
    if isinstance(value, list) and 'items' in schema:
        for index, item in enumerate(value):
            found.extend(errors(item, schema['items'], root, f'{where}[{index}]'))
    return found


def validate_document(document):
    """Return the messages for a findings document against findings-v1.json."""
    return errors(document, load(FINDINGS_SCHEMA))


def validate_answer(answer):
    """Return the messages for a model's answer against answer-v1.json."""
    return errors(answer, load(ANSWER_SCHEMA))

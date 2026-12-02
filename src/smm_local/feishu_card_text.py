"""Readable Card 1/2 fields, in declared order; no action/media execution."""
import json


def extract(raw):
    try:
        value = raw.get('body', {}).get('content')
        card = json.loads(value) if isinstance(value, str) else value
    except (ValueError, TypeError):
        return '', 'unsupported'
    if not isinstance(card, dict):
        return '', 'unsupported'
    lines, partial = [], False

    def text(value):
        nonlocal partial
        if isinstance(value, str):
            return value
        if isinstance(value, (bool, int, float)):
            return str(value)
        if isinstance(value, dict) and value.get('tag') in {'plain_text', 'lark_md', 'markdown', 'text', 'a'}:
            return value.get('content', value.get('text', '')) if isinstance(value.get('content', value.get('text', '')), str) else ''
        if value is not None:
            partial = True
        return ''

    def add(value):
        if value:
            lines.append(value)

    def nodes(elements):
        nonlocal partial
        if not isinstance(elements, list):
            partial = True
            return
        for node in elements:
            if not isinstance(node, dict):
                partial = True
                continue
            tag = node.get('tag')
            if tag in {'markdown', 'plain_text', 'lark_md', 'text'}:
                add(text(node))
            elif tag == 'div':
                add(text(node.get('text')))
                for field in node.get('fields', []):
                    add(text(field.get('text')) if isinstance(field, dict) else '')
            elif tag in {'collapsible_panel', 'form', 'column'}:
                if tag == 'collapsible_panel':
                    header = node.get('header', {})
                    if isinstance(header, dict):
                        add(text(header.get('title')))
                nodes(node.get('elements', []))
            elif tag == 'column_set':
                nodes(node.get('columns', []))
            elif tag == 'table':
                columns, rows = node.get('columns'), node.get('rows')
                if not isinstance(columns, list) or not isinstance(rows, list) or not all(isinstance(c, dict) and isinstance(c.get('name'), str) for c in columns):
                    partial = True
                    continue
                add('\t'.join(text(c.get('display_name', c['name'])) for c in columns))
                for row in rows:
                    if not isinstance(row, dict):
                        partial = True
                        continue
                    add('\t'.join(text(row.get(c['name'])) for c in columns))
            elif tag == 'note':
                nodes(node.get('elements', []))
            elif tag in {'hr', 'img', 'button', 'action', 'select_static', 'select_person', 'input', 'date_picker', 'overflow', 'checker'}:
                # These nodes are not interpreted as arbitrary text/URLs.
                if tag in {'img', 'button', 'action'}:
                    partial = True
            else:
                partial = True
    header = card.get('header')
    if isinstance(header, dict):
        add(text(header.get('title')))
        add(text(header.get('subtitle')))
    body = card.get('body', card)
    if not isinstance(body, dict):
        return '', 'unsupported'
    if 'elements' not in body:
        partial = True
    nodes(body.get('elements', []))
    result = '\n'.join(lines).replace('\r\n', '\n').replace('\r', '\n')
    if '请升级' in result and '查看内容' in result:
        return '', 'unsupported'
    return result, 'partial' if partial else 'card_text'

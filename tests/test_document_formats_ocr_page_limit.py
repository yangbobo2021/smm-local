"""Real50/51 OCR-needed pages; page count is distinct from total PDF pages."""
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import re

import pdfplumber
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
import pytest

from document_helpers import Fixture, ROOT, observe
from document_formats_fixtures import docx_fixture
from test_document_formats_retry import ENGINE, DATA, FONT, keep, cli

pytestmark = pytest.mark.skipif(not all((ENGINE, DATA, FONT)), reason='requires real Tesseract and language data')


def normalized(value): return re.sub(r'\s+', '', value).casefold()
def sha(raw): return hashlib.sha256(raw).hexdigest()


def pages(key, count):
    out = BytesIO();canvas = Canvas(out, pagesize=(144, 72));canvas.setFont('Helvetica', 9)
    canvas.drawString(8, 36, key + 'NATIVE');canvas.showPage();truth = []
    font = ImageFont.truetype(FONT, 36)
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
    for index in range(count):
        code = alphabet[index // len(alphabet)] + alphabet[index % len(alphabet)];text = key + ' PAGE ' + code
        image = Image.new('RGB', (600, 300), 'white');draw = ImageDraw.Draw(image)
        assert draw.textbbox((0, 0), text, font=font)[2] < 560
        draw.text((25, 105), text, font=font, fill='black')
        truth.append({'page': index + 2, 'text': text, 'pixels_sha256': sha(image.tobytes())})
        canvas.drawImage(ImageReader(image), 0, 0, width=144, height=72);canvas.showPage()
    canvas.save();raw = out.getvalue()
    with pdfplumber.open(BytesIO(raw)) as pdf:
        assert len(pdf.pages) == count + 1 and pdf.pages[0].chars
        assert all(not p.chars and len(p.images) == 1 for p in pdf.pages[1:])
    return raw, truth


@pytest.mark.parametrize('key', ['ALPHA', 'BETA'])
def test_real_fifty_ocr_pages_and_fifty_first_partial_boundary(tmp_path, monkeypatch, key):
    f = Fixture(tmp_path);project = f.project('literal OCR pages');control = tmp_path / 'ocr-limit';control.mkdir()
    inputs = {}
    for count in (50, 51):
        raw, truth = pages(key, count);path = f.file(key + str(count) + '.pdf', raw=raw)
        inputs[path.name] = {'raw': raw, 'truth': truth, 'count': count}
        keep('ocr-page-limit/inputs/' + path.name, raw)
        keep('ocr-page-limit/truth/' + path.name + '.json', json.dumps(truth).encode())
    raw, truth = docx_fixture(key + 'CONTROL');path = f.file('control.docx', raw=raw)
    status = cli(f, 'processing-status')
    configured = cli(f, 'processing-configure', '--expected-revision', status['config']['revision'],
        '--ocr-executable', ENGINE, '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')
    assert configured['ocr']['ready']
    hooks = tmp_path / 'hooks';hooks.mkdir()
    (hooks / 'sitecustomize.py').write_text('from document_formats_ocr_limit_observer import install\ninstall()\n')
    monkeypatch.setenv('SMM_008_OCR_LIMIT_CONTROL', str(control))
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join([str(hooks), str(ROOT / 'tests'), str(ROOT / 'src')]))
    source = f.add(f.root / 'docs', projects=[project]);f.refresh(source)
    rows = {Path(r['path']).name: r for r in f.files(source)}
    assert set(rows) == set(inputs) | {'control.docx'}
    hits = f.search(key + 'NATIVE', scope='project', project_id=project, local=True, limit=50)['results']
    assert {h['id'] for h in hits} == {rows[name]['id'] for name in inputs}
    for name, item in inputs.items():
        row = rows[name];hit, = [h for h in hits if h['id'] == row['id']]
        expected_status = 'ready' if item['count'] == 50 else 'partial'
        assert row['latest_attempt']['status'] == expected_status
        value = f.read(hit, start=0, end=hit['text_length']);assert value['processing_status'] == expected_status
        assert key + 'NATIVE' in value['text'] and value['tables'] == []
        for page in item['truth'][:50]:
            assert normalized(value['text']).count(normalized(page['text'])) == 1
            locations = [loc for loc in value['locations'] if loc.get('page') == page['page']]
            assert locations and all(loc['method'] == 'ocr' and 0 <= loc['confidence'] <= 100 for loc in locations)
            assert all(len(loc['bbox']) == 4 and all(0 <= n <= 1 for n in loc['bbox']) for loc in locations)
        token = row['latest_attempt']['attempt_id'];calls = [json.loads(l) for l in (control / (token + '.jsonl')).read_bytes().splitlines()]
        assert len(calls) == 50 and {c['child']['page'] for c in calls} == set(range(2, 52))
        assert all(c['returncode'] == c['actual_returncode'] == 0 and 0 < c['timeout'] <= 30 for c in calls)
        assert len({(c['child']['pid'], c['child']['created']) for c in calls}) == 50
        for call in calls:
            body = (control / call['stdout_file']).read_bytes()
            assert len(body) == call['stdout_bytes'] and sha(body) == call['stdout_sha256']
            assert call['child']['token'] == token and Path(call['child']['exe']).resolve() == Path(ENGINE).resolve()
        if item['count'] == 51:
            last = item['truth'][-1]
            assert normalized(last['text']) not in normalized(value['text'])
            assert any(e['page'] == 52 and '50' in e['reason'] for e in value['coverage']['errors'])
            assert any(u['page'] == 52 and u['method'] == 'ocr' and u['status'] == 'failed' for u in value['coverage']['units'])
        else: assert value['coverage']['errors'] == []
        original = f.client.post('/api/documents/original', json={'reference': hit['reference']})
        assert original.status_code == 200 and original.content == item['raw']
        keep('ocr-page-limit/downloads/' + name, original.content)
        observe('literal-ocr-pages', {'count': item['count'], 'row': row, 'read': value, 'calls': calls})
    control_hit, = f.search(truth['words'][0].split()[0], scope='project', project_id=project, local=True, limit=50)['results']
    assert rows['control.docx']['latest_attempt']['status'] == 'ready'
    assert all(word in f.read(control_hit, start=0, end=control_hit['text_length'])['text'] for word in truth['words'])
    for path in control.iterdir(): keep('ocr-page-limit/observer/' + path.name, path.read_bytes())

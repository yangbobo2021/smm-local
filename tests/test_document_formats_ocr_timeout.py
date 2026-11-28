"""Real Tesseract suspension reaches the unchanged30s page deadline."""
from io import BytesIO
import json
import os
from pathlib import Path
import time

from PIL import Image, ImageDraw, ImageFont
import psutil
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
import pytest

from document_helpers import Fixture, ROOT, observe
from document_formats_fixtures import docx_fixture
from test_document_formats_ocr_page_limit import normalized, sha
from test_document_formats_retry import ENGINE, DATA, FONT, keep, cli, retry_args

pytestmark = pytest.mark.skipif(os.name != 'posix' or not all((ENGINE, DATA, FONT)),
    reason='actual same-user POSIX suspended Tesseract page-budget component')


def material(key, native):
    stream = BytesIO();canvas = Canvas(stream, pagesize=(144, 72))
    if native:
        canvas.setFont('Helvetica', 9);canvas.drawString(8, 36, key + 'NATIVE');canvas.showPage()
    image = Image.new('RGB', (600, 300), 'white');font = ImageFont.truetype(FONT, 32)
    text = key + ' OCR TIMEOUT';draw = ImageDraw.Draw(image)
    assert draw.textbbox((0, 0), text, font=font)[2] < 560
    draw.text((25, 105), text, font=font, fill='black')
    canvas.drawImage(ImageReader(image), 0, 0, width=144, height=72)
    if native:
        # The scanned page itself has usable native content, so this reaches
        # the preflight-raster/reused-image deadline path, not only a native
        # preceding page followed by an otherwise pure scan.
        canvas.setFont('Helvetica',9);canvas.drawString(8,60,key+'HEADER')
    canvas.showPage();canvas.save()
    return stream.getvalue(), text


@pytest.mark.parametrize('key', ['ALPHA', 'BETA'])
def test_real_page_timeout_preserves_native_content_and_saved_capture_retry(tmp_path, monkeypatch, key):
    f = Fixture(tmp_path);project = f.project('real OCR timeout');control = tmp_path / 'ocr-timeout';control.mkdir()
    hooks = tmp_path / 'hooks';hooks.mkdir()
    (hooks / 'sitecustomize.py').write_text('from document_formats_ocr_limit_observer import install\ninstall()\n')
    monkeypatch.setenv('SMM_008_OCR_LIMIT_CONTROL', str(control))
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join([str(hooks), str(ROOT / 'tests'), str(ROOT / 'src')]))
    state = cli(f, 'processing-status')
    assert cli(f, 'processing-configure', '--expected-revision', state['config']['revision'],
        '--ocr-executable', ENGINE, '--ocr-data-dir', DATA, '--languages', 'chi_sim+eng')['ocr']['ready']
    materials = {}
    for kind, native in (('mixed', True), ('scan', False)):
        raw, text = material(key, native)
        path = f.file('normal/' + kind + '.pdf', raw=raw)
        materials[kind] = {'raw': raw, 'ocr_text': text, 'native': native}
        keep('ocr-timeout/inputs/' + kind + '.pdf', raw)
    control_raw, control_truth = docx_fixture(key + 'BUDGETCONTROL')
    f.file('normal/control.docx', raw=control_raw)
    normal_source = f.add(f.root / 'docs/normal', projects=[project]);f.refresh(normal_source)
    normal = {Path(r['path']).name: r for r in f.files(normal_source)}
    assert len(normal) == 3 and all(r['latest_attempt']['status'] == 'ready' for r in normal.values())
    def snapshot(row, raw):
        ref = {'reference': row['original_reference']}
        text = f.read(ref, start=0, end=row['text_length'])
        assert (text['id'], text['version'], text['processing_version'], text['sha256']) == (row['id'], row['version'], row['processing_version'], sha(raw))
        tables = [f.read(ref, view='table', table_id=t['table_id'], row_start=1, row_end=t['rows']+1,
                         column_start=1, column_end=t['columns']+1) for t in text['tables']]
        info = f.read(ref, view='original-info');assert info['available'] and info['bytes'] == len(raw) and info['sha256'] == sha(raw)
        original = f.client.post('/api/documents/original', json=ref)
        assert original.status_code == 200 and original.content == raw
        return {'text': text, 'tables': tables, 'info': info}
    saved = {}
    for name, row in normal.items():
        raw = control_raw if name == 'control.docx' else materials[Path(name).stem]['raw']
        saved[name] = snapshot(row, raw)
        if name != 'control.docx': assert normalized(materials[Path(name).stem]['ocr_text']) in normalized(saved[name]['text']['text'])
        else: assert all(word in saved[name]['text']['text'] for word in control_truth['words'])
    for kind, item in materials.items(): f.file('fault/' + kind + '.pdf', raw=item['raw'])
    (control / 'stop-real-ocr').touch()
    fault_source = f.add(f.root / 'docs/fault', projects=[project]);f.refresh(fault_source)
    faults = {Path(r['path']).name: r for r in f.files(fault_source)}
    assert set(faults) == {'mixed.pdf', 'scan.pdf'}
    stopped = []
    for name, row in faults.items():
        item = materials[Path(name).stem];token = row['latest_attempt']['attempt_id']
        calls = [json.loads(l) for l in (control / (token + '.jsonl')).read_bytes().splitlines()]
        call, = calls;stopped.append(call)
        assert call['error'] == 'TimeoutExpired' and call['actual_returncode'] == -9
        assert call['child']['token'] == token and call['child']['stopped_status'] == psutil.STATUS_STOPPED
        assert 25 < call['timeout'] <= 30
        page_budget=call['page_budget']
        assert page_budget['deadline']==page_budget['started']+30
        assert page_budget['prepared_image_supplied']==item['native']
        if item['native']:
            assert page_budget['prepared_image_reused'] and page_budget['outer_deadline']==page_budget['deadline']
        assert call['timeout'] - .3 <= call['finished_at'] - call['started_at'] <= call['timeout'] + 3
        assert call['started_at'] <= call['child']['stopped_at'] < call['finished_at']
        try:
            old = psutil.Process(call['child']['pid'])
            assert old.create_time() != call['child']['created'] or old.status() == psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess: pass
        if item['native']:
            assert row['latest_attempt']['status'] == 'partial' and (row['version'], row['processing_version']) == (1, 1)
            value = snapshot(row, item['raw'])['text']
            assert key + 'NATIVE' in value['text'] and normalized(item['ocr_text']) not in normalized(value['text'])
            assert value['text'].count(key+'HEADER')==1
            header=value['text'].index(key+'HEADER')
            assert any(loc['start']<=header<loc['end'] and loc['page']==2 and loc['method']=='native' for loc in value['locations'])
            assert any(e['page'] == 2 and '30' in e['reason'] for e in value['coverage']['errors'])
        else:
            assert row['latest_attempt']['status'] == 'failed' and row['published_snapshot'] is None
            assert (row['version'], row['processing_version']) == (0, 0) and '30' in row['latest_attempt']['error']
        assert row['retry_target'] and row['retry_target']['capture_id'] == row['latest_attempt']['capture_id']
        observe('actual-ocr-page-timeout', {'kind': name, 'row': row, 'call': call})
    for name, row in normal.items():
        raw = control_raw if name == 'control.docx' else materials[Path(name).stem]['raw']
        assert snapshot(row, raw) == saved[name]
    (control / 'stop-real-ocr').unlink()
    for name, row in faults.items():
        path = f.root / 'docs/fault' / name;path.unlink()
        result = cli(f, *retry_args(row, row['retry_target']))
        assert result['latest_attempt']['capture_id'] == row['latest_attempt']['capture_id']
        assert result['latest_attempt']['attempt_id'] != row['latest_attempt']['attempt_id']
        assert result['latest_attempt']['status'] == 'ready'
        current, = [r for r in f.files(fault_source) if r['id'] == row['id']]
        assert current['version'] == 1 and current['processing_version'] == (2 if name == 'mixed.pdf' else 1)
        value = snapshot(current, materials[Path(name).stem]['raw'])['text']
        assert normalized(materials[Path(name).stem]['ocr_text']) in normalized(value['text'])
        if name == 'mixed.pdf':
            rejected = f.client.post('/api/documents/read', json={'reference': row['original_reference']})
            assert rejected.status_code == 400
    for path in control.iterdir(): keep('ocr-timeout/observer/' + path.name, path.read_bytes())
    observe('actual-ocr-timeouts-complete', {'key': key, 'failures': stopped, 'unchanged_controls': list(normal)})

"""Installed ordinary-user OCR failures caused by real task-owned OS I/O.

No validator/renderer/OCR replacement. Existing native H originals separately
prove real Tesseract cancellation and service-owned language-loss recovery.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from document_formats_lifecycle_privacy import remember


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def private_components(config, output):
    """Preserve actual runtime layout; fault files have independent inodes."""
    source = Path(config['materials'])
    material = json.loads(source.read_text(encoding='utf-8'))
    own = output.parent / (output.name + '-components')
    own.mkdir(mode=0o700)
    binary_dir = own / 'runtime' / 'bin'
    binary_dir.mkdir(parents=True)
    original = Path(material['ocr_executable'])
    engine = binary_dir / original.name
    shutil.copy2(original, engine)
    if os.name != 'nt':
        engine.chmod(0o700)
    # Prepared POSIX bundles keep their runtime libraries beside bin/:
    # macOS uses @executable_path/../lib, Linux uses $ORIGIN/../lib.
    # Preserve that declared private prefix on both; Windows DLLs are
    # alongside the executable. No original library bytes are modified.
    if os.name != 'nt':
        library = original.parent.parent / 'lib'
        if library.is_dir():
            def immutable_library(src, dest):
                try:
                    os.link(src, dest)
                except OSError:
                    shutil.copy2(src, dest)
            shutil.copytree(library, own / 'runtime' / 'lib',
                            symlinks=True, copy_function=immutable_library)
    elif os.name == 'nt':
        for dll in original.parent.iterdir():
            if dll.is_file() and dll.suffix.lower() == '.dll':
                shutil.copy2(dll, binary_dir / dll.name)
    data = own / 'tessdata'
    data.mkdir()
    originals = {str(original): digest(original)}
    for language in ('eng', 'chi_sim'):
        src = Path(material['ocr_data_dir']) / (language + '.traineddata')
        dest = data / src.name
        shutil.copy2(src, dest)
        assert dest.read_bytes() == src.read_bytes()
        assert (dest.stat().st_dev, dest.stat().st_ino) != (src.stat().st_dev, src.stat().st_ino)
        originals[str(src)] = digest(src)
    assert engine.read_bytes() == original.read_bytes()
    assert (engine.stat().st_dev, engine.stat().st_ino) != (original.stat().st_dev, original.stat().st_ino)
    version = subprocess.run([str(engine), '--version'], capture_output=True, timeout=15)
    (own / 'actual-version.stdout').write_bytes(version.stdout)
    (own / 'actual-version.stderr').write_bytes(version.stderr)
    assert version.returncode == 0, version.stderr
    material.update(ocr_executable=str(engine), ocr_data_dir=str(data))
    target = own / 'materials.json'
    target.write_text(json.dumps(material, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    derived = {**config, 'materials': str(target),
               'read_paths': sorted({*config.get('read_paths', []), str(own)})}
    return derived, own, originals


def windows_sddl(probe, target, *, restore=None):
    """Observe owner/group/DACL and restore the exact original DACL only."""
    script = probe.out / 'task-component-acl.ps1'
    if not script.exists():
        script.write_text("""param([string]$Target,[string]$Saved='')
$ErrorActionPreference='Stop'
$sections=[System.Security.AccessControl.AccessControlSections]::Access -bor [System.Security.AccessControl.AccessControlSections]::Owner -bor [System.Security.AccessControl.AccessControlSections]::Group
if ($Saved) {
 $acl=Get-Acl -LiteralPath $Target
 $acl.SetSecurityDescriptorSddlForm($Saved,[System.Security.AccessControl.AccessControlSections]::Access)
 Set-Acl -LiteralPath $Target -AclObject $acl
}
(Get-Acl -LiteralPath $Target).GetSecurityDescriptorSddlForm($sections)
""", encoding='utf-8')
    exe = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    return probe.run('actual-component-acl', [exe, '-NoProfile', '-NonInteractive',
        '-ExecutionPolicy', 'Bypass', '-File', script, str(target), *([restore] if restore else [])]).strip()


def prepare_component_acls(probe, own):
    """Stabilize NTFS auto-inheritance on private copies before fault baselines.

    Set-Acl can mark a newly copied file's DACL auto-inherited on its first
    write. Do that setup before recording the fault baseline; retain exact
    owner/group/ACE comparison, and require subsequent writes to be idempotent.
    Original prepared materials and product permissions are never changed.
    """
    if os.name != 'nt':
        return
    targets = [Path(probe.materials['ocr_executable']),
               Path(probe.materials['ocr_data_dir']) / 'chi_sim.traineddata']
    for index, target in enumerate(targets):
        assert target.is_relative_to(own) and target.is_file() and not target.is_symlink()
        before = windows_sddl(probe, target)
        prepared = windows_sddl(probe, target, restore=before)
        # The observed NTFS setup transition may add only SE_DACL_AUTO_INHERITED.
        # Owner, group, ordered ACEs and all other DACL flags stay byte-exact.
        assert prepared == before or ('D:' in before and 'D:AI' not in before
            and prepared == before.replace('D:', 'D:AI', 1)), (before, prepared)
        assert windows_sddl(probe, target, restore=prepared) == prepared
        probe.save('component-acl-preparation-' + str(index), {
            'path': str(target), 'before': before, 'prepared': prepared,
            'idempotent': True, 'scope': 'Task-owned component copy, before any fault baseline'})


@contextmanager
def component_fault(probe, kind, own):
    """Real ENOENT/read EACCES/launch EACCES; exact own-file restoration."""
    target = (Path(probe.materials['ocr_data_dir']) / 'chi_sim.traineddata'
              if kind == 'permission' else Path(probe.materials['ocr_executable']))
    assert target.is_relative_to(own) and target.is_file() and not target.is_symlink()
    before = {'path': str(target), 'sha256': digest(target), 'mode': stat.S_IMODE(target.stat().st_mode),
              'device': target.stat().st_dev, 'inode': target.stat().st_ino, 'actor': probe.actor()}
    if os.name == 'nt':
        before['sddl'] = windows_sddl(probe, target)
    moved = target.with_suffix(target.suffix + '.task-disabled')
    assert not moved.exists()
    sid = before['actor'].get('sid')
    try:
        if kind == 'engine':
            target.rename(moved)
        elif os.name == 'nt':
            assert sid and not before['actor'].get('is_admin', False)
            right = '(RD)' if kind == 'permission' else '(X)'
            # Deny file data only; owner READ_CONTROL remains available so
            # the actual fault DACL can be observed and restored exactly.
            probe.run('component-deny-' + kind, ['icacls.exe', target, '/deny', '*' + sid + ':' + right])
        else:
            assert os.geteuid() == os.getuid() != 0
            target.chmod(0 if kind == 'permission' else 0o600)
        try:
            if kind == 'execute':
                assert digest(target) == before['sha256'], 'Launch-only denial must preserve readable bytes'
                subprocess.run([str(target), '--version'], capture_output=True, timeout=15, check=False)
            else:
                with target.open('rb') as stream:
                    stream.read(1)
        except OSError as error:
            assert isinstance(error, FileNotFoundError if kind == 'engine' else PermissionError)
            denied = {'type': type(error).__name__, 'errno': error.errno,
                      'winerror': getattr(error, 'winerror', None), 'text': str(error),
                      'operation': 'actual-executable-launch' if kind == 'execute' else 'actual-file-read'}
        else:
            raise AssertionError('The actual OS component operation was not denied')
        probe.save('actual-component-fault-' + str(len(probe.calls)),
                   {'kind': kind, 'before': before, 'actual_os_error': denied,
                    'fault_sddl': windows_sddl(probe, target) if os.name == 'nt' and kind != 'engine' else None})
        yield denied
    finally:
        if kind == 'engine':
            if moved.exists():moved.rename(target)
        elif os.name == 'nt':
            assert windows_sddl(probe, target, restore=before['sddl']) == before['sddl']
        else:
            target.chmod(before['mode'])
        assert target.is_file() and digest(target) == before['sha256']
        assert (target.stat().st_dev, target.stat().st_ino) == (before['device'], before['inode'])
        if os.name == 'nt':assert windows_sddl(probe, target) == before['sddl']
        else:assert stat.S_IMODE(target.stat().st_mode) == before['mode']
        probe.save('actual-component-restored-' + str(len(probe.calls)), {'kind': kind, 'before': before,
            'after_mode': stat.S_IMODE(target.stat().st_mode),
            'after_sddl': windows_sddl(probe, target) if os.name == 'nt' else None})


def compose_pdf(*sources):
    """Use already locked PDFium for test-only page assembly; no new dependency."""
    import pypdfium2 as pdfium
    result = pdfium.PdfDocument.new()
    try:
        for raw, pages in sources:
            with pdfium.PdfDocument(raw) as document:result.import_pages(document, pages=pages)
        output = BytesIO();result.save(output);return output.getvalue()
    finally:result.close()


def scan_page_truth(scan_label, page):
    """Freeze page/ink rectangles from the input drawing, before processing."""
    from PIL import Image, ImageDraw, ImageFont
    from test_document_formats_retry import FONT
    image = Image.new('RGB', (2000, 600), 'white')
    draw = ImageDraw.Draw(image); font = ImageFont.truetype(FONT, 64)
    words = [scan_label + ' RETRY 73428', 'CAPTURED ORIGINAL 12345.67']
    paragraphs = [{'text': text, 'bbox': [v / (2000 if i % 2 == 0 else 600)
        for i, v in enumerate(draw.textbbox((100, y), text, font=font))]}
        for text, y in zip(words, (130, 300))]
    image.close()
    return {'page': page, 'width': 600, 'height': 180, 'method': 'ocr', 'paragraphs': paragraphs}


def pdf_source_positions(value, truth, *, failed_pages=()):
    """Check every source page and paragraph, including restored OCR pages."""
    from test_document_formats_pdf_ocr import normal, assert_box
    pages = truth['pdf_positions']; failed_pages = set(failed_pages)
    units = value['coverage']['units']
    assert len(units) == len(pages) and {u['page'] for u in units} == {p['page'] for p in pages}
    expected = []
    for page in pages:
        unit = next(u for u in units if u['page'] == page['page'])
        assert unit['method'] == page['method']
        assert unit['status'] == ('failed' if page['page'] in failed_pages else 'ready')
        if page['page'] in failed_pages:
            continue
        expected.extend((page, paragraph) for paragraph in page['paragraphs'])
    assert len(value['locations']) == len(expected)
    for page, paragraph in expected:
        matches = [loc for loc in value['locations']
            if normal(value['text'][loc['start']:loc['end']]) == normal(paragraph['text'])]
        assert len(matches) == 1
        loc = matches[0]
        assert 0 <= loc['start'] < loc['end'] <= len(value['text'])
        assert loc['page'] == page['page'] and loc['method'] == page['method']
        assert (loc['page_width'], loc['page_height'], loc['rotation']) == (page['width'], page['height'], 0)
        box = loc['bbox']
        assert len(box) == 4 and 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1
        assert_box(box, paragraph['bbox'])


def unique_scan(probe, scan_label, identity):
    """Identical known OCR pixels, unique legal PDF metadata/raw for each upload."""
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    from test_document_formats_retry import FONT
    image = Image.new('RGB', (2000, 600), 'white')
    draw = ImageDraw.Draw(image); font = ImageFont.truetype(FONT, 64)
    words = [scan_label + ' RETRY 73428', 'CAPTURED ORIGINAL 12345.67']
    draw.text((100, 130), words[0], fill='black', font=font)
    draw.text((100, 300), words[1], fill='black', font=font)
    output = BytesIO(); document = canvas.Canvas(output, pagesize=(600, 180), invariant=1, pageCompression=1)
    document.setTitle(identity)
    document.drawImage(ImageReader(image), 0, 0, width=600, height=180)
    document.showPage(); document.save(); image.close()
    raw = output.getvalue(); truth = {'words': words, 'excluded': [identity], 'tables': [], 'pdf_positions': [scan_page_truth(scan_label, 1)]}
    probe.keep('inputs/' + identity + '.pdf', raw)
    probe.keep('truth/' + identity + '.json', json.dumps(truth).encode())
    return {'kind': 'ocrpdf', 'format': 'pdf', 'label': identity, 'raw': raw, 'truth': truth,
            'query': scan_label, 'sha256': hashlib.sha256(raw).hexdigest()}


def hybrid(probe, label, scan_label):
    """Independent native paragraph + a genuine scanned body page."""
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from test_document_formats_retry import scan_pdf
    first = BytesIO()
    drawing = canvas.Canvas(first, pagesize=(360, 180))
    anchor = 'PRESERVED' + label
    drawing.drawString(30, 100, anchor)
    drawing.showPage()
    drawing.save()
    raw = compose_pdf((first.getvalue(), [0]), (scan_pdf(scan_label), [0]))
    truth = {'words': [anchor, scan_label + ' RETRY 73428', 'CAPTURED ORIGINAL 12345.67'],
             'anchor': anchor, 'excluded': [], 'tables': [],
             'pdf_positions': [{'page': 1, 'width': 360, 'height': 180, 'method': 'native',
                 'paragraphs': [{'text': anchor, 'bbox': [30 / 360, (180 - 100 - (12 + pdfmetrics.getDescent('Helvetica', 12))) / 180,
                     (30 + pdfmetrics.stringWidth(anchor, 'Helvetica', 12)) / 360,
                     (180 - 100 - pdfmetrics.getDescent('Helvetica', 12)) / 180]}]}, scan_page_truth(scan_label, 2)]}
    probe.keep('inputs/' + label + '.pdf', raw)
    probe.keep('truth/' + label + '.json', json.dumps(truth).encode())
    return {'kind': 'ocrpdf', 'format': 'pdf', 'label': label, 'raw': raw, 'truth': truth,
            'query': anchor, 'sha256': hashlib.sha256(raw).hexdigest()}


# Public-read oracle adapted from installed_lifecycle.snapshot for native table + failed third page.
def snapshot(probe, item, *, reference=None):
    role = item.get('read_role', item['role'])
    project = item.get('read_project', item['project'])
    found = probe.request(role, probe.path(role, '/documents/search'), probe.body(role,
        query=item['query'], scope='project', project_id=project['id'], limit=50,
        **({'local': True} if role == 'a' else {})))
    own = [hit for hit in found['results'] if hit['origin'] == probe.expected_origin(item)]
    assert len(own) == 1
    hit = own[0]
    assert hit['version'] == item['version'] and hit['processing_version'] == item['processing_version']
    assert hit['sha256'] == item['sha256'] and hit['processing_status'] == item.get('status', 'ready')
    assert hit['format'] == item['format']
    ref = reference or hit['reference']
    value = probe.request(role, probe.path(role, '/documents/read'), probe.body(role,
        reference=ref, start=0, end=hit['text_length']))
    for key in ('origin', 'format', 'sha256', 'text_sha256', 'result_sha256', 'version', 'processing_version', 'processing_status'):
        assert value[key] == hit[key]
    assert value['text'] and value['text_length'] == len(value['text'])
    assert (value['start'], value['end']) == (0, len(value['text']))
    assert (value['start_line'], value['end_line']) == (1, 1 + value['text'].count('\n', 0, len(value['text']) - 1))
    assert hit['text'] == value['text'][hit['start']:hit['end']]
    assert hit['start_line'] == 1 + value['text'].count('\n', 0, hit['start'])
    assert hit['end_line'] == 1 + value['text'].count('\n', 0, hit['end'] - 1)
    if item.get('status') == 'partial':
        truth = item['truth']
        probe.text_oracle(value['text'], truth, False)
        from document_formats_protocol_positions import text_positions
        native_pages = {p['page'] for p in truth['native_positions']['pages']}
        failed_page = truth['known_failure']['page']
        units = value['coverage']['units']
        assert len(units) == len(native_pages) + 1
        assert {u['page'] for u in units} == native_pages | {failed_page}
        assert all(u['method'] == 'native' and u['status'] == 'ready' for u in units if u['page'] in native_pages)
        failure = next(u for u in units if u['page'] == failed_page)
        assert failure['method'] == 'ocr' and failure['status'] == 'failed' and '1600' in failure['reason']
        assert len(value['coverage']['errors']) == 1
        error = value['coverage']['errors'][0]
        assert error['page'] == failed_page and error['method'] == 'ocr' and '1600' in error['reason']
        text_positions({**value, 'coverage': {**value['coverage'], 'units': [u for u in units if u['page'] in native_pages]}}, truth)
    else:
        probe.text_oracle(value['text'], item['truth'], item['kind'] == 'ocrpdf')
        assert value['coverage']['errors'] == []
        from document_formats_protocol_positions import text_positions
        if item['truth'].get('pdf_positions'):
            pdf_source_positions(value, item['truth'])
        else:
            text_positions(value, item['truth'])
    expected = item['truth'].get('tables', [])
    tables = []
    for summary in value['tables']:
        table = probe.request(role, probe.path(role, '/documents/read'), probe.body(role,
            reference=ref, view='table', table_id=summary['table_id'], row_start=1,
            row_end=summary['rows'] + 1, column_start=1, column_end=summary['columns'] + 1))
        assert table['origin'] == value['origin'] and table['version'] == value['version']
        assert table['processing_version'] == value['processing_version'] and table['sha256'] == value['sha256']
        assert table['table_id'] == summary['table_id'] and table['location'] == summary['location']
        for field in ('format', 'text_sha256', 'result_sha256'):
            assert table[field] == value[field]
        from document_formats_protocol_positions import table_positions
        checked_table = table
        if item.get('status') == 'partial':
            native_pages = {p['page'] for p in item['truth']['native_positions']['pages']}
            # Complete third-page OCR failure is independently checked above.
            checked_table = {**table, 'coverage': {**table.get('coverage', {}),
                'units': [u for u in table.get('coverage', {}).get('units', []) if u['page'] in native_pages]}}
        table_positions(checked_table, item['truth'])
        tables.append(table)
    assert len(tables) == len({table['table_id'] for table in tables}) == len(expected)
    for truth in expected:
        assert sum(probe.table_oracle(table, truth) and
            all(table['location'].get(k) == v for k, v in truth['location'].items()) for table in tables) == 1
    info = probe.request(role, probe.path(role, '/documents/read'), probe.body(role, reference=ref, view='original-info'))
    assert info['origin'] == value['origin'] and info['available'] is True
    assert info['format'] == item['format'] and info['version'] == item['version']
    assert info['processing_version'] == item['processing_version'] and info['result_sha256'] == value['result_sha256']
    assert info['sha256'] == item['sha256'] and info['bytes'] == len(item['raw'])
    assert probe.raw_original(role, ref) == item['raw']
    remember(probe, item, publication=value)
    return {'reference': ref, 'hit': hit, 'text': value, 'tables': tables, 'info': info}


def partial_snapshot(probe, item, entry, error_path):
    role = item['role']
    found = probe.request(role, probe.path(role, '/documents/search'), probe.body(role,
        query=item['truth']['anchor'], scope='project', project_id=item['project']['id'], limit=50,
        **({'local': True} if role == 'a' else {})))
    hits = [h for h in found['results'] if h['origin'] == probe.expected_origin(item)]
    assert len(hits) == 1
    hit = hits[0]
    assert hit['format'] == item['format'] and hit['sha256'] == item['sha256']
    assert hit['version'] == item['version'] and hit['processing_version'] == item['processing_version']
    assert hit['processing_status'] == 'partial'
    value = probe.request(role, probe.path(role, '/documents/read'), probe.body(role,
        reference=hit['reference'], start=0, end=hit['text_length']))
    for key in ('origin', 'format', 'sha256', 'text_sha256', 'result_sha256', 'version', 'processing_version', 'processing_status'):
        assert value[key] == hit[key]
    assert value['result_sha256'] == entry['published_snapshot']['result_sha256']
    assert value['text'] == item['truth']['anchor'] and value['tables'] == []
    assert value['text_sha256'] == hashlib.sha256(value['text'].encode('utf-8')).hexdigest()
    assert value['text_length'] == len(value['text'])
    assert (value['start'], value['end'], value['start_line'], value['end_line']) == (0, len(value['text']), 1, 1)
    assert hit['text'] == value['text'][hit['start']:hit['end']]
    assert hit['start_line'] == hit['end_line'] == 1
    pdf_source_positions(value, item['truth'], failed_pages={2})
    assert value['processing_status'] == 'partial'
    assert value['sha256'] == item['sha256'] and value['version'] == value['processing_version'] == 1
    units = value['coverage']['units']
    assert len(units) == 2 and {u['page'] for u in units} == {1, 2}
    native, failed = (next(u for u in units if u['page'] == number) for number in (1, 2))
    assert native['method'] == 'native' and native['status'] == 'ready'
    assert failed['method'] == 'ocr' and failed['status'] == 'failed' and error_path in failed['reason']
    assert len(value['coverage']['errors']) == 1
    error = value['coverage']['errors'][0]
    assert error['page'] == 2 and error['method'] == 'ocr' and error_path in error['reason']
    assert value['locations'] and all(p['page'] == 1 and p['method'] == 'native' for p in value['locations'])
    assert probe.raw_original(role, hit['reference']) == item['raw']
    probe.save('usable-native-partial-' + item['label'], {'entry': entry, 'hit': hit, 'read': value})
    return {'reference': hit['reference'], 'hit': hit, 'text': value, 'tables': []}


def visible(probe, item, entry, serial):
    from test_document_formats_web_uploads import assert_ui_snapshot
    from document_formats_lifecycle_visual import capture
    role = item['role']
    actual = {**entry, 'display_name': item['label'] + '.pdf'}
    with probe.browser(role, 'real-component-failure-' + str(serial)) as browser:
        browser.project(item['project'], library=True)
        assert_ui_snapshot(browser.page, 'local' if role == 'a' else 'hub', actual, 'pdf')
        proof = capture(browser.page, 'local' if role == 'a' else 'hub', actual, 'pdf',
                        browser.evidence / 'actual-component-failure.png')
        probe.save('component-visible-' + str(serial), {'entry': actual, 'capture': proof,
                                                      'browser_events': browser.events})


def web_replacement(probe, item, raw, previous, serial):
    """Actually choose a replacement file in the creator Web; no HTTP substitute."""
    from playwright.sync_api import expect
    from document_formats_upload_transport import wait
    from document_formats_installed_lifecycle import library_entry
    from test_document_formats_web_uploads import assert_ui_snapshot
    from document_formats_lifecycle_visual import capture
    role = item['role']; owner = 'local' if role == 'a' else 'hub'
    probe.phase = 'explicit-upload'
    requests = []
    selected_name = 'replacement-' + item['label'] + '.pdf'
    with probe.browser(role, 'component-web-replacement-' + str(serial)) as browser:
        browser.project(item['project'], library=True)
        target = browser.page.locator('#doc-library-list .result' if role == 'a' else '#hub-library-list .result').filter(has_text=item['id'])
        expect(target).to_have_count(1)
        control = target.get_by_label('更新文档 ' + previous['display_name'], exact=True)
        expect(control).to_be_visible()
        def preserve_request(request):
            if request.method != 'PUT' or not request.url.startswith(browser.base + probe.path(role, '/documents/uploads/')):
                return
            body = request.post_data_buffer
            assert isinstance(body, bytes)
            digest = hashlib.sha256(body).hexdigest()
            file = 'web-replacement-requests/' + str(serial) + '/' + digest + '.bin'
            probe.keep(file, body)
            requests.append({'path': request.url[len(browser.base):], 'bytes': len(body),
                'sha256': digest, 'header_sha256': request.headers.get('x-chunk-sha256'), 'file': file})
        browser.page.on('request', preserve_request)
        start = len(browser.events)
        with browser.page.expect_response(lambda response: response.request.method == 'POST'
                and response.url.startswith(browser.base + probe.path(role, '/documents/uploads/'))
                and response.url.endswith('/commit')) as committed:
            with browser.page.expect_file_chooser() as chosen:
                control.click()
            chosen.value.set_files({'name': selected_name, 'mimeType': 'application/octet-stream', 'buffer': raw})
        response = committed.value
        assert response.status == 200, response.text()
        receipt = response.json()
        assert receipt['document_id'] == item['id']
        assert receipt['capture_id'] != previous['latest_attempt']['capture_id']
        assert receipt['attempt_id'] != previous['latest_attempt']['attempt_id']
        waited = wait(probe, role, item['id'])
        failed = library_entry(probe, role, item['id'])
        assert failed['latest_attempt'] == waited['latest_attempt']
        assert failed['latest_attempt']['capture_id'] == receipt['capture_id']
        assert failed['latest_attempt']['attempt_id'] == receipt['attempt_id']
        assert failed['latest_attempt']['status'] == 'failed'
        assert failed['published_snapshot'] == previous['published_snapshot']
        assert failed['version'] == previous['version'] and failed['processing_version'] == previous['processing_version']
        assert failed['display_name'] == previous['display_name']
        browser.page.wait_for_timeout(50)
        events = browser.events[start:]
        begins = [event for event in events if event['method'] == 'POST' and event['path'] == probe.path(role, '/documents/uploads')]
        assert len(begins) == 1 and begins[0]['status'] == 200
        body = begins[0]['request']
        expected = {'document_id': item['id'], 'project_id': item['project']['id'],
            'project_key': item['project']['source_key'] if role == 'hub' else item['project']['stable_key'],
            'expected_version': previous['version'], 'expected_processing_version': previous['processing_version'],
            'expected_revision': previous['source_revision'], 'capture_id': previous['latest_attempt']['capture_id'],
            'expected_attempt_id': previous['latest_attempt']['attempt_id'], 'name': selected_name,
            'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        if role == 'hub':expected.update(probe.hub_context)
        assert all(body.get(key) == value for key, value in expected.items())
        assert isinstance(body.get('submission_id'), str) and body['submission_id']
        started = json.loads(browser.responses[begins[0]['sha256']])
        block = started['block_bytes']; upload_id = started['upload_id']
        assert started['received_parts'] == [], 'Fixture must exercise actual fresh Web file bytes, not dedup-only metadata'
        chunks = [raw[offset:offset + block] for offset in range(0, len(raw), block)]
        probe.save('web-replacement-transport-observation-' + str(serial), {'begin': started, 'actual_requests': requests, 'expected_chunks': len(chunks), 'events': events})
        assert len(requests) == len(chunks), (len(requests), len(chunks), started)
        for index, (request, wanted) in enumerate(zip(requests, chunks)):
            assert request['path'] == probe.path(role, '/documents/uploads/' + upload_id + '/parts/' + str(index))
            assert (probe.out / 'attachments' / request['file']).read_bytes() == wanted
            assert request['bytes'] == len(wanted) and request['sha256'] == request['header_sha256'] == hashlib.sha256(wanted).hexdigest()
        assert len([event for event in events if event['method'] == 'POST' and event['path'] == probe.path(role, '/documents/uploads/' + upload_id + '/commit') and event['status'] == 200]) == 1
        assert not [event for event in events if event['method'] == 'PUT' and event['path'] == probe.path(role, '/documents/library/' + item['id'])]
        # Await the real UI's terminal generation; do not require the same
        # browser turn as the already-observed backend terminal state.
        expect(target.locator('[data-native-detail="latest_attempt"]')).to_contain_text('"failed"', timeout=20000)
        assert_ui_snapshot(browser.page, owner, failed, 'pdf')
        picture = capture(browser.page, owner, failed, 'pdf', browser.evidence / 'actual-web-replacement-failed.png')
        probe.save('actual-web-submitted-replacement-' + str(serial), {'role': role, 'document_id': item['id'],
            'before': previous, 'selected_name': selected_name, 'input_sha256': hashlib.sha256(raw).hexdigest(),
            'input_bytes': len(raw), 'events': events, 'raw_chunk_requests': requests, 'commit': receipt,
            'failed': failed, 'capture': picture, 'actual_file_chooser': True})
    probe.phase = 'archive-only'
    return failed


def execute(config_path, output):
    from document_formats_wheel_preflight import verify_wheel_inputs
    from document_formats_installed_protocols import FormatProbe
    from document_formats_installed_lifecycle import (
        upload, retry, reject_old, library_entry, unchanged_publication, remember, inspect_default_off)
    from document_formats_protocol_guards import events, controls, assert_read_only
    original_config = json.loads(config_path.read_text(encoding='utf-8-sig'))
    verify_wheel_inputs(original_config, config_path.parent)
    config, own, source_components = private_components(original_config, output)
    probe = FormatProbe(config, output)
    bindings = probe.version_bindings()
    probe.save('execution-source-bindings', {'files': bindings,
        'runner_sha256': digest(__file__), 'original_target_sha256': digest(config_path),
        'derived_config': config, 'source_components': source_components})
    results = []
    try:
        prepare_component_acls(probe, own)
        probe.prepare_formats()
        probe.browser_uploads()
        controls(probe)
        for item in probe.items:
            assert item['entry']['version'] == item['entry']['processing_version'] == 1
            item.update(version=1, processing_version=1)
        serial = 0
        for role in ('a', 'hub'):
            control = next(i for i in probe.items if i['role'] == role and i['kind'] == 'docx')
            stable = snapshot(probe, control)
            for fault in ('engine', 'permission', 'execute'):
                for state in ('none', 'ready', 'partial', 'usable-native'):
                    for index in range(2):
                        serial += 1
                        suffix = chr(65 + serial // 26) + chr(65 + serial % 26)
                        label = 'ALPHA' + suffix
                        scan_label = 'ALPHA' if index == 0 else 'BETA'
                        newer = hybrid(probe, label, scan_label) if state == 'usable-native' else unique_scan(probe, scan_label, label)
                        # Identity comes from two independent IDs/projects, and
                        # the managed filename remains unique across fault states.
                        newer['label'] = label
                        if state in {'ready', 'partial'}:
                            item = probe.material('nativepdf', 'N' + suffix)
                            assert item['truth']['tables'], 'Old published state must contain nonempty tables'
                            if state == 'partial':
                                from document_formats_partial_fixture import partial_pdf
                                extra, extra_truth = partial_pdf('EXTRA' + suffix, probe.materials['font']['path'])
                                item['raw'] = compose_pdf((item['raw'], None), (extra, [1]))
                                item.update(sha256=hashlib.sha256(item['raw']).hexdigest(), status='partial')
                                item['truth']['known_failure'] = {'page': 3, 'reason_contains': '1600'}
                                probe.keep('inputs/' + item['label'] + '-partial.pdf', item['raw'])
                                probe.keep('truth/' + item['label'] + '-partial.json', json.dumps(item['truth']).encode())
                        else:
                            item = dict(newer)
                        item.update(role=role, project=probe.projects[role][index], version=1, processing_version=1)
                        previous = saved = None
                        if state in {'ready', 'partial'}:
                            previous = upload(probe, item, item['raw'])
                            assert previous['published_snapshot']['status'] == ('partial' if state == 'partial' else 'ready')
                            item.update(id=previous['id'], path=Path(previous['path']))
                            probe.items.append(item)
                            probe.register_source_paths()
                            saved = snapshot(probe, item)
                            previous = library_entry(probe, role, item['id'])
                        probe.phase = 'prepare'
                        cached = probe.cli(role, 'documents', 'processing-status')
                        assert cached['ocr']['ready'] is True
                        with component_fault(probe, fault, own) as os_failure:
                            still_cached = probe.cli(role, 'documents', 'processing-status')
                            assert still_cached['config'] == cached['config']
                            assert still_cached['ocr']['ready'] is True
                            if fault == 'engine' and state in {'ready', 'partial'}:
                                # This subset additionally proves real chooser submission,
                                # rather than merely opening a page after an HTTP failure.
                                from document_formats_lifecycle_privacy import remember
                                remember(probe, item, newer['raw'])
                                failed = web_replacement(probe, item, newer['raw'], previous, serial)
                                remember(probe, item, newer['raw'], failed)
                            else:
                                failed = upload(probe, item, newer['raw'], replacement=previous)
                            error_path = ('OCR执行失败' if fault == 'execute' else Path(probe.materials['ocr_executable']).name if fault == 'engine' else 'chi_sim.traineddata')
                            if state == 'usable-native':
                                assert failed['latest_attempt']['status'] == 'partial'
                                item.update(id=failed['id'], path=Path(failed['path']))
                                saved_partial = partial_snapshot(probe, item, failed, error_path)
                            else:
                                assert failed['latest_attempt']['status'] == 'failed'
                                assert error_path in failed['latest_attempt']['error']
                                if state == 'none':
                                    assert failed['published_snapshot'] is None
                                    assert failed['version'] == failed['processing_version'] == 0
                                    item.update(id=failed['id'], path=Path(failed['path']))
                                else:
                                    assert failed['published_snapshot'] == previous['published_snapshot']
                                    unchanged_publication(snapshot(probe, item, reference=saved['reference']), saved)
                            if previous is None:
                                probe.items.append(item)
                                probe.register_source_paths()
                            visible(probe, item, failed, serial)
                            start = len(events(probe))
                            probe.phase = 'read-only'
                            unchanged_publication(snapshot(probe, control, reference=stable['reference']), stable)
                            assert_read_only(probe, start)
                        probe.phase = 'prepare'
                        checked = probe.cli(role, 'documents', 'processing-status', '--check')
                        assert checked['ocr']['ready'] is True
                        assert checked['config']['revision'] == cached['config']['revision']
                        path = Path(failed['path'])
                        assert path.is_relative_to(probe.out) and path.is_file()
                        path.unlink()
                        item.update(path=path, **{k: newer[k] for k in ('raw', 'truth', 'sha256', 'kind', 'query')})
                        item['status'] = 'ready'
                        retry_start = len(events(probe))
                        finished = retry(probe, role, failed)
                        assert finished['latest_attempt']['status'] == 'ready'
                        expected = (1, 2) if state == 'usable-native' else (1, 1) if state == 'none' else (2, 2)
                        assert (finished['version'], finished['processing_version']) == expected
                        item.update(version=expected[0], processing_version=expected[1])
                        recovered = snapshot(probe, item)
                        retried_events = events(probe)[retry_start:]
                        assert not [e for e in retried_events if e['kind'] == 'source-open']
                        assert not [e for e in retried_events if e['kind'] == 'network-call' and not e['allowed']]
                        probe.save('saved-capture-no-source-attempt-' + str(serial), {'events': retried_events})
                        if saved:
                            reject_old(probe, role, saved)
                        if state == 'usable-native':
                            reject_old(probe, role, saved_partial)
                        probe.save('real-component-case-' + str(serial), {'role': role, 'fault': fault,
                            'state': state, 'actual_os_error': os_failure, 'cached_before': cached,
                            'failed_or_partial': failed, 'restored_check': checked, 'ready': finished,
                            'full_recovered': recovered, 'source_removed': str(path)})
                        results.append({'role': role, 'fault': fault, 'state': state, 'index': index,
                                        'document_id': item['id']})
        assert len(results) == 48 and len({x['document_id'] for x in results}) == 48
        initial_hub = probe.request('hub', '/v1/documents/files')
        assert not [row for row in initial_hub if row.get('origin', {}).get('device_id') == probe.device_identities['a']]
        probe.cli('a', 'documents', 'sync')
        inspect_default_off(probe, events(probe))
        assert probe.request('hub', '/v1/documents/files') == initial_hub
        assert probe.version_bindings() == bindings
        assert all(digest(path) == expected for path, expected in source_components.items())
    except BaseException:
        probe.save('failure', {'traceback': traceback.format_exc()})
        raise
    finally:
        probe.cleanup()
    probe.save('result', {'status': 'passed', 'scope': 'Actual OS engine-loss/read-denial/launch-denial installed E supplement with eight actual Web-submitted failed replacements; not native H or wholeSC5/R008.',
                         'actor': probe.actor(), 'cases': results, 'source_unchanged': True})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target-config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    execute(args.target_config.resolve(), args.output.resolve())

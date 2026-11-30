"""JBIG2 pixels survive the same guarded intermediate as other PDF images."""
from io import BytesIO
from pathlib import Path
import hashlib
import pytest
from PIL import Image, ImageChops
import pypdfium2
from pdfminer.pdfparser import PDFParser
from pdfminer.pdfdocument import PDFDocument
from pdfminer.pdfpage import PDFPage
from pdfminer.pdftypes import resolve1
from document_formats_jbig2_fixture import fixture
from test_document_formats_retry import keep
from smm_local.document_formats.pdf_guard import intermediate
from test_hub_documents_contracts import w


def pixels(raw):
    with pypdfium2.PdfDocument(raw) as doc:
        page=doc[0]
        try:
            bitmap=page.render(scale=1)
            try:
                with bitmap.to_pil() as value:return value.convert('RGB').tobytes()
            finally:bitmap.close()
        finally:page.close()


def pattern(width, variant):
    image=Image.new('1',(width,3),255)
    for point in ((0,0),(3,0),(width-1,0),(2,1),(4,1),(7,2),(width-2,2)):
        image.putpixel(point,0)
    if variant:image=ImageChops.invert(image.convert('L')).convert('1')
    return image


@pytest.mark.parametrize('mask',[False,True],ids=['gray','mask'])
@pytest.mark.parametrize('invert',[False,True],ids=['normal','inverted'])
def test_jbig2_guard_preserves_non_aligned_pixels_masks_and_decode(tmp_path,mask,invert):
    inline=False
    # @case-id: TC-008-pdf-jbig2
    for variant,width in enumerate((13,17)):
        image=pattern(width,variant);raw=fixture(image,mask=mask,invert=invert,inline=inline)
        keep('jbig2/input-'+str(variant)+'.pdf',raw)
        # Independent source control at cell centers: no SMM output is truth.
        with pypdfium2.PdfDocument(raw) as doc:
            page=doc[0];bitmap=page.render(scale=1)
            try:
                with bitmap.to_pil() as rendered:
                    for y in range(3):
                        for x in range(width):
                            expected=image.getpixel((x,y))
                            if invert:expected=255-expected
                            actual=rendered.convert('L').getpixel((int((x+.5)*240/width),int((y+.5)*120/3)))
                            assert actual==expected
                    png=BytesIO();rendered.save(png,format="PNG");keep("jbig2/source-pixels-"+str(variant)+".png",png.getvalue())
            finally:bitmap.close();page.close()
        before=hashlib.sha256(raw).hexdigest();out=tmp_path/(str(variant)+'.pdf')
        report=intermediate(raw,out)
        assert pixels(out.read_bytes())==pixels(raw)
        assert hashlib.sha256(raw).hexdigest()==before and report['pages']==1
        keep('jbig2/decoded-'+str(variant)+'.pdf',out.read_bytes())
        if not inline:
            document=PDFDocument(PDFParser(BytesIO(out.read_bytes())))
            page=next(PDFPage.create_pages(document))
            obj=resolve1(next(iter(resolve1(page.resources['XObject']).values())))
            assert not obj.attrs.get('Filter') and obj.get_data()==image.tobytes()


def test_jbig2_output_admission_precedes_native_decoder(monkeypatch):
    """Unit state control; not a claim of real 128MiB expansion acceptance."""
    from pdfminer.pdftypes import PDFStream
    from pdfminer.psparser import LIT
    from smm_local.document_formats.pdf_guard import Budget,TOTAL_LIMIT
    from smm_local.document_formats.pdf_jbig2 import raster
    from document_formats_jbig2_fixture import encoded_image
    called=[];original=pypdfium2.PdfDocument
    def open_pdf(*args,**kwargs):called.append(True);return original(*args,**kwargs)
    monkeypatch.setattr(pypdfium2,'PdfDocument',open_pdf)
    image=pattern(13,0);data=encoded_image(image);packed=len(image.tobytes())
    attrs={'Width':13,'Height':3,'BitsPerComponent':1,'ColorSpace':LIT('DeviceGray')}
    stream=PDFStream(attrs,data);budget=Budget();budget.total=TOTAL_LIMIT-packed+1
    with pytest.raises(ValueError,match='解压'):
        raster(stream,data,{},budget,resolve1)
    assert called==[]
    budget=Budget();budget.total=TOTAL_LIMIT-packed
    raw,_=raster(stream,data,{},budget,resolve1)
    assert raw==image.tobytes() and budget.total==TOTAL_LIMIT and len(called)==1
    called.clear()
    for bad in ({**attrs,'Width':16000001},{**attrs,'ColorSpace':LIT('DeviceRGB'),'Width':1}):
        with pytest.raises(ValueError):raster(PDFStream(bad,data),data,{},Budget(),resolve1)
        assert called==[]


@pytest.mark.parametrize('owner',['local','hub'])
def test_jbig2_real_creator_project_search_text_original_and_direct_sync(w,owner,monkeypatch):
    import os
    from PIL import ImageDraw,ImageFont
    from test_document_formats_recovery_identity import hub_cli
    from test_document_formats_retry import cli
    from document_helpers import deny_source_reads
    from document_formats_sync_observer import install
    from document_helpers import observe
    engine=os.environ.get('SMM_008_OCR_EXECUTABLE');data=os.environ.get('SMM_008_OCR_DATA');font=os.environ.get('SMM_008_FONT')
    if not all((engine,data,font)):pytest.skip('requires explicitly prepared real OCR materials; no acceptance when skipped')
    if owner=='hub':
        project=w.hub_project('JBIG2 project')
        status=hub_cli(w,'processing-status')
        hub_cli(w,'processing-configure','--expected-revision',str(status['config']['revision']),'--ocr-executable',engine,'--ocr-data-dir',data,'--languages','eng+chi_sim')
        paths=w.root/'jbig2-hub';paths.mkdir()
    else:
        project=w.project('JBIG2 project')
        status=cli(w.local,'processing-status')
        cli(w.local,'processing-configure','--expected-revision',status['config']['revision'],'--ocr-executable',engine,'--ocr-data-dir',data,'--languages','eng+chi_sim')
        paths=w.local.root/'jbig2-local';paths.mkdir()
    originals={}
    for label,number in [('ALPHA','73428'),('BETA','92641')]:
        image=Image.new('1',(1600,600),255)
        draw=ImageDraw.Draw(image);face=ImageFont.truetype(font,64)
        draw.text((80,100),label+' SCAN '+number,font=face,fill=0)
        draw.text((80,300),'SMM ORIGINAL TEXT',font=face,fill=0)
        raw=fixture(image);path=paths/(label+'.pdf');path.write_bytes(raw)
        originals[number]={'raw':raw,'path':path,'words':[label,'SCAN',number,'SMM','ORIGINAL','TEXT']}
        keep('jbig2/source-'+label+'.pdf',raw)
    if owner=='hub':
        source=hub_cli(w,'add',str(paths),'--project-id',str(project['id']))
        hub_cli(w,'refresh','--source-id',source['id'])
        search=lambda q:w.search_hub(q,scope='project',project_id=project['id'],limit=50)['results']
        read=lambda h,**kw:w.read_hub(h,**kw)
    else:
        source=w.local.add(paths,[project]);w.local.refresh(source)
        search=lambda q:w.local.search(q,scope='project',project_id=project,local=True,limit=50)['results']
        read=lambda h,**kw:w.local.read(h,**kw)
    refs={}
    for number,item in originals.items():
        hits=search(number);assert len(hits)==1
        hit=hits[0];body=read(hit,start=0,end=hit['text_length'])
        assert hit['sha256']==hashlib.sha256(item['raw']).hexdigest()
        assert all(word in body['text'].upper() for word in item['words']),body['text']
        assert body['profile']['jbig2_decoder']=='pdfium-mask-1bit-v1'
        assert any(unit.get('method')=='ocr' and unit.get('status')=='ready' for unit in body['coverage']['units'])
        client=w.hub if owner=='hub' else w.local.client;prefix='/v1' if owner=='hub' else '/api'
        original=client.post(prefix+'/documents/original',json={'reference':hit['reference'],**(w.context() if owner=='hub' else {})})
        assert original.status_code==200 and original.content==item['raw']
        keep('jbig2/download-'+number+'.pdf',original.content)
        observe('jbig2-real-'+number,{'owner':owner,'hit':hit,'read':body,'original_sha256':hashlib.sha256(original.content).hexdigest()})
        refs[number]=body
    assert len({body['id'] for body in refs.values()})==2
    import json
    db=w.pair.local if owner=='local' else w.pair.remote
    tasks=db.db_path.resolve().parent/'.document-snapshots'/'tasks'
    completed=[]
    for task in tasks.iterdir():
        state_path=task/'supervision.json';cleanup_path=task/'cleanup.json'
        if not state_path.exists():continue
        state=json.loads(state_path.read_text())
        cleanup=json.loads(cleanup_path.read_text())
        assert state['status']=='completed' and cleanup['stopped'] is True
        assert state['token']==task.name==cleanup['token']
        assert state['peak_rss']<=1024**3 and state['seconds']<=300
        completed.append(state)
        keep('jbig2/supervision/'+task.name+'/supervision.json',state_path.read_bytes())
        keep('jbig2/supervision/'+task.name+'/cleanup.json',cleanup_path.read_bytes())
    assert len(completed)==2
    observe('jbig2-actual-content-tasks',{'owner':owner,'tasks':completed})
    if owner=='local':
        # World routes JSON over authenticated ASGI; route byte traffic through
        # that same real endpoint rather than a nonexistent localhost listener.
        from smm_local import federation
        wire=[]
        def binary(config,route,raw=None,*,method='PUT',payload=None,headers=None):
            args={'headers':headers or {}}
            if payload is not None:args['json']=payload
            elif raw is not None:args['content']=raw
            response=w.hub.request(method,'/v1'+route,**args)
            wire.append({'method':method,'route':route,'status':response.status_code})
            if raw is not None:keep('jbig2/wire-'+str(len(wire))+'.bin',raw)
            observe('jbig2-wire-'+str(len(wire)),wire[-1])
            if response.status_code>=400:raise federation.HubUnavailable(response.text,status=response.status_code)
            return response.json() if 'json' in response.headers.get('content-type','') else response.content
        monkeypatch.setattr(federation,'_request_binary',binary)
        for item in originals.values():item['path'].unlink()
        denied=deny_source_reads(monkeypatch,*[item['path'] for item in originals.values()])
        parsing=install(monkeypatch)
        w.policy(project,True);w.sync()
        target=w.hub_project_for(project)
        for number,item in originals.items():
            hits=w.search_hub(number,scope='project',project_id=target['id'],limit=50)['results'];assert len(hits)==1
            body=w.read_hub(hits[0],start=0,end=hits[0]['text_length'])
            for key in ('text','profile','coverage','locations','tables','sha256','result_sha256'):
                assert body[key]==refs[number][key],key
            original=w.hub.post('/v1/documents/original',json={**w.context(),'reference':hits[0]['reference']})
            assert original.status_code==200 and original.content==item['raw']
            keep('jbig2/direct-index-'+number+'.pdf',original.content)
        assert parsing==[] and denied==[]


def test_real_dictionary_reference_is_lossless_and_charged_once(tmp_path):
    import os,struct
    from document_formats_pdf_security_fixture import pdf_objects,stream
    from document_helpers import observe
    reference=os.environ.get('SMM_008_JBIG2_REFERENCE')
    if not reference:pytest.skip('requires fixed SHA upstream JBIG2 dictionary reference')
    raw=Path(reference).read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='3836f0fd40b139800e251a01905d7e06233016dfd144fa1774dcbdca4031047b'
    keep('jbig2/upstream-reference.pdf',raw)
    # Inspect the independent original, then duplicate its image while sharing
    # the one global stream. One global output plus two image outputs is due.
    doc=PDFDocument(PDFParser(BytesIO(raw)));page=next(PDFPage.create_pages(doc))
    image=resolve1(next(iter(resolve1(page.resources['XObject']).values())))
    global_stream=resolve1(resolve1(image.attrs['DecodeParms'])['JBIG2Globals'])
    width,height=image.attrs['Width'],image.attrs['Height'];global_bytes=global_stream.get_data()
    packed=((width+7)//8)*height
    attrs=(f'/Type /XObject /Subtype /Image /Width {width} /Height {height} /BitsPerComponent 1 /ImageMask true /Filter /JBIG2Decode /DecodeParms << /JBIG2Globals 6 0 R >>').encode()
    content=b'q 300 0 0 300 0 0 cm /A Do Q q 300 0 0 300 300 0 cm /B Do Q'
    repeated=pdf_objects([b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 300] /Resources << /XObject << /A 5 0 R /B 7 0 R >> >> /Contents 4 0 R >>',stream(b'',content),stream(attrs,image.rawdata),stream(b'',global_bytes),stream(attrs,image.rawdata)])
    for label,source in [('original',raw),('shared',repeated)]:
        target=tmp_path/(label+'.pdf');report=intermediate(source,target)
        assert pixels(source)==pixels(target.read_bytes())
        assert report['jbig2_decodes']==(1 if label=='original' else 2)
        if label=='shared':
            assert report['decoded_bytes']==2*packed+len(global_bytes)+len(content)
            assert report['page_content_bytes']=={1:len(content)}
        keep('jbig2/'+label+'-source.pdf',source);keep('jbig2/'+label+'-decoded.pdf',target.read_bytes())
        observe('jbig2-dictionary-'+label,{'source_sha256':hashlib.sha256(source).hexdigest(),'report':report,'global_output_bytes':len(global_bytes),'one_image_output_bytes':packed,'pixel_bytes_equal':True})


@pytest.mark.parametrize('value',[b'17',b'5 0 R'],ids=['not-stream','self-cycle'])
def test_invalid_jbig2_globals_are_rejected_before_native_open(tmp_path,monkeypatch,value):
    from document_formats_pdf_security_fixture import pdf_objects,stream
    from document_formats_jbig2_fixture import encoded_image
    image=pattern(13,0)
    attrs=b'/Type /XObject /Subtype /Image /Width 13 /Height 3 /BitsPerComponent 1 /ColorSpace /DeviceGray /Filter /JBIG2Decode /DecodeParms << /JBIG2Globals '+value+b' >>'
    raw=pdf_objects([b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 240 120] /Resources << /XObject << /Raster 5 0 R >> >> /Contents 4 0 R >>',stream(b'',b'q 240 0 0 120 0 0 cm /Raster Do Q'),stream(attrs,encoded_image(image))])
    called=[]
    def forbidden(*args,**kw):called.append(True);raise AssertionError('invalid Globals reached native decoder')
    monkeypatch.setattr(pypdfium2,'PdfDocument',forbidden)
    with pytest.raises(ValueError,match='字典'):
        intermediate(raw,tmp_path/'invalid.pdf')
    assert called==[]


@pytest.mark.parametrize('kind',['color-key','soft-mask'])
def test_jbig2_isolated_decoder_excludes_masks_and_keeps_final_semantics(tmp_path,monkeypatch,kind):
    import zlib
    from document_formats_pdf_security_fixture import pdf_objects,stream
    from document_formats_jbig2_fixture import encoded_image
    from document_helpers import observe
    image=pattern(13,0);encoded=encoded_image(image)
    mask=b' /Mask [1 1]' if kind=='color-key' else b' /SMask 6 0 R'
    attrs=b'/Type /XObject /Subtype /Image /Width 13 /Height 3 /BitsPerComponent 1 /ColorSpace /DeviceGray /Filter /JBIG2Decode'+mask
    content=b'q 0.2 0.3 0.8 rg 0 0 240 120 re f Q q 240 0 0 120 0 0 cm /Raster Do Q'
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 240 120] /Resources << /XObject << /Raster 5 0 R >> >> /Contents 4 0 R >>',stream(b'',content),stream(attrs,encoded)]
    if kind=='soft-mask':
        alpha=bytes([64,128,255]*13)
        objects.append(stream(b'/Type /XObject /Subtype /Image /Width 13 /Height 3 /BitsPerComponent 8 /ColorSpace /DeviceGray /Filter /FlateDecode',zlib.compress(alpha)))
    raw=pdf_objects(objects);expected=pixels(raw);seen=[];real=pypdfium2.PdfDocument
    def inspect(isolated,*args,**kw):
        assert isinstance(isolated,bytes) and isolated!=raw
        doc=PDFDocument(PDFParser(BytesIO(isolated)));page=next(PDFPage.create_pages(doc))
        img=resolve1(next(iter(resolve1(page.resources['XObject']).values())))
        assert set(img.attrs)=={'Type','Subtype','Width','Height','BitsPerComponent','ImageMask','Decode','Filter','Length'}
        assert img.attrs['ImageMask'] is True and img.attrs['Decode']==[1,0]
        assert (img.attrs['Width'],img.attrs['Height'],img.attrs['BitsPerComponent'])==(13,3,1)
        assert img.rawdata==encoded
        assert set(doc.catalog)=={'Type','Pages'} and len(list(PDFPage.create_pages(doc)))==1
        assert {obj for xref in doc.xrefs for obj in xref.get_objids()}=={1,2,3,4,5}
        seen.append(hashlib.sha256(isolated).hexdigest())
        return real(isolated,*args,**kw)
    with monkeypatch.context() as probe:
        probe.setattr(pypdfium2,'PdfDocument',inspect)
        report=intermediate(raw,tmp_path/'decoded.pdf')
    assert len(seen)==1 and pixels((tmp_path/'decoded.pdf').read_bytes())==expected
    keep('jbig2/'+kind+'-source.pdf',raw);keep('jbig2/'+kind+'-decoded.pdf',(tmp_path/'decoded.pdf').read_bytes())
    observe('jbig2-isolated-'+kind,{'isolated_sha256':seen,'report':report,'original_mask_applied_once':True})

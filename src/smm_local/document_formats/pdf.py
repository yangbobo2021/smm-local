"""Creator-side PDF text and explicit grids over a guarded private PDF."""
from __future__ import annotations
from pathlib import Path
import tempfile
import time
import pdfplumber
from ..document_results import Builder
from .pdf_guard import intermediate


def box(value,page):
    x0,top,x1,bottom=value;left,ybase,_,_=page.bbox
    result=[(x0-left)/page.width,(top-ybase)/page.height,(x1-left)/page.width,(bottom-ybase)/page.height]
    if any(x < -0.00001 or x > 1.00001 for x in result):raise ValueError('PDF定位越过显示页面')
    return [max(0.0,min(1.0,float(v))) for v in result]


def inside(char,rect):
    x=(char['x0']+char['x1'])/2;y=(char['top']+char['bottom'])/2
    return rect[0]<=x<=rect[2] and rect[1]<=y<=rect[3]


def usable(text):return '(cid:' not in text and '\ufffd' not in text


def native_cells(table,page):
    cells={}
    for ri,row in enumerate(table.rows,1):
        for ci,rect in enumerate(row.cells,1):
            cell=page.filter(lambda item,rect=rect:item.get('object_type')!='char' or inside(item,rect))
            cells[(ri,ci)]=[{'text':line['text'],'bbox':box((line['x0'],line['top'],line['x1'],line['bottom']),page),
                'glyph_boxes':[box((ch['x0'],ch['top'],ch['x1'],ch['bottom']),page) for ch in line['chars'] if str(ch.get('text','')).strip()]}
                for line in cell.extract_text_lines(strip=True,return_chars=True) if line['text'].strip() and usable(line['text'])]
    return cells


def grid(table):
    rows=table.rows
    if not rows:return None
    columns=len(rows[0].cells)
    if not columns or any(len(row.cells)!=columns or any(cell is None for cell in row.cells) for row in rows):return None
    xs=sorted({x for row in rows for cell in row.cells for x in (cell[0],cell[2])});ys=sorted({y for row in rows for cell in row.cells for y in (cell[1],cell[3])})
    if len(xs)!=columns+1 or len(ys)!=len(rows)+1:return None
    for ri,row in enumerate(rows):
        for ci,cell in enumerate(row.cells):
            if any(abs(a-b)>0.01 for a,b in zip(cell,(xs[ci],ys[ri],xs[ci+1],ys[ri+1]))):return None
    values=table.extract()
    if len(values)!=len(rows) or any(len(row)!=columns or any(value is None for value in row) for row in values):return None
    return values


def native_image_regions(document,number,page,images,native_boxes):
    """Keep uncovered raster ink; never infer coverage from a header alone.

    Inspect the displayed pixels, including masks/clipping/transforms. Only
    uniform regions or pixels covered by the existing native deduplication
    boxes can be excluded without starting/probing OCR.
    """
    from PIL import ImageDraw
    from .ocr import render_page,PageFailure
    import pypdfium2
    regions=[box((image['x0'],image['top'],image['x1'],image['bottom']),page) for image in images]
    remaining=[];excluded=[]
    for rect in regions:
        if any(a<=rect[0] and b<=rect[1] and c>=rect[2] and d>=rect[3] for a,b,c,d in native_boxes):excluded.append(rect)
        else:remaining.append(rect)
    if not remaining:return remaining,excluded,None
    try:raster=render_page(document,number)
    except (PageFailure,pypdfium2.PdfiumError):return remaining,excluded,None
    try:
        width,height=raster.size;unknown=[]
        for rect in remaining:
            bounds=tuple(max(0,min(width if i%2==0 else height,round(v*(width if i%2==0 else height)))) for i,v in enumerate(rect))
            if bounds[2]<=bounds[0] or bounds[3]<=bounds[1]:unknown.append(rect);continue
            crop=raster.crop(bounds)
            try:
                w,h=crop.size;corners={crop.getpixel(point) for point in ((0,0),(w-1,0),(0,h-1),(w-1,h-1))}
                if len(corners)==1:
                    draw=ImageDraw.Draw(crop);background=next(iter(corners))
                    for a,b,c,d in native_boxes:
                        if a<rect[2] and c>rect[0] and b<rect[3] and d>rect[1]:
                            # A source glyph and a resampled image may fall
                            # on adjacent device pixels at300dpi. Cover that
                            # one-pixel quantization fringe, not a whole line
                            # or table that might contain unread scan text.
                            draw.rectangle([a*width-bounds[0]-1,b*height-bounds[1]-1,c*width-bounds[0]+1,d*height-bounds[1]+1],fill=background)
                uniform=all(a==b for a,b in crop.getextrema())
            finally:crop.close()
            (excluded if uniform else unknown).append(rect)
        prepared=raster if unknown else None
        if prepared is not None:raster=None
        return unknown,excluded,prepared
    finally:
        if raster is not None:raster.close()


def parse(raw,raw_sha,profile,*,config=None):
    builder=Builder('pdf',raw_sha,{**profile,'pdf_pipeline':'guarded-native-local-ocr-v4'});partial=False;unsupported=False;ocr_pages=0
    # Geometric candidates are not an exhaustive semantic layout detector.
    # Disclose the table boundary even when no supported grid was found;
    # discovered non-grid instances still carry their own partial coverage.
    builder.coverage['table_structure']={
        'supported_scope':'single_page_horizontal_complete_rectangular_grid_without_merges',
        'outside_scope_status':'unsupported',
        'unsupported_structures':['borderless','nested','cross_page','merged','diagonal','handwritten','unreliable_segmentation'],
        'detection':'geometric_candidates_only_not_exhaustive',
    }
    # Worker cwd is its private, supervised task directory, never a source path.
    with tempfile.TemporaryDirectory(prefix='pdf-',dir=Path.cwd()) as directory:
        decoded=Path(directory)/'decoded.pdf';budget=intermediate(raw,decoded)
        if budget.get('jbig2_decodes'):builder.profile['jbig2_decoder']='pdfium-mask-1bit-v1'
        with pdfplumber.open(decoded) as pdf:
            for number,original in enumerate(pdf.pages,1):
                page=original
                if original.cropbox!=original.bbox:page=original.crop(original.cropbox,strict=False)
                base={'page':number,'page_width':page.width,'page_height':page.height,'rotation':original.rotation,'method':'native'}
                chars=page.chars
                unreliable=any(not usable(str(char.get('text',''))) for char in chars)
                ocr_deadline=time.monotonic()+30 if unreliable else None
                ready=[];events=[];unreliable_tables=[];cell_cache={}
                for found in page.find_tables():
                    values=grid(found)
                    if values is None:
                        partial=True;unsupported=True;builder.coverage['units'].append({**base,'kind':'table','bbox':box(found.bbox,page),'status':'unsupported','reason':'表格不在完整单页矩形网格范围'})
                    else:
                        if any(not usable(text) for row in values for text in row):
                            unreliable_tables.append(found);cell_cache[found]=native_cells(found,page)
                            # Preserve reliable fragments on OCR failure, but
                            # never publish replacement glyphs as native words
                            # or claim their unknown cells are genuinely blank.
                            values=[[text if usable(text) else ('\n'.join(line['text'] for line in cell_cache[found][(ri,ci)]) or None)
                                for ci,text in enumerate(row,1)] for ri,row in enumerate(values,1)]
                        ready.append(found);events.append((found.bbox[1],found.bbox[0],'table',found,values))
                outside=page.filter(lambda item:item.get('object_type')!='char' or not any(inside(item,t.bbox) for t in ready))
                for line in outside.extract_text_lines(strip=True,return_chars=True):
                    if not line['text'].strip():continue
                    if not usable(line['text']):continue
                    events.append((line['top'],line['x0'],'text',line,None))
                native_boxes=[box(t.bbox,page) for t in ready]
                native_boxes.extend(box((v['x0'],v['top'],v['x1'],v['bottom']),page) for _,__,kind,v,___ in events if kind=='text')
                regions=[box((image['x0'],image['top'],image['x1'],image['bottom']),page) for image in page.images]
                prepared=None
                if regions and native_boxes and not unreliable:
                    ocr_deadline=time.monotonic()+30
                    # Grid geometry alone does not prove that a cell's raster
                    # text is present in its native text layer.
                    text_boxes=[box((ch['x0'],ch['top'],ch['x1'],ch['bottom']),page) for ch in chars
                        if str(ch.get('text','')).strip() and ch['x1']>ch['x0'] and ch['bottom']>ch['top']]
                    regions,excluded,prepared=native_image_regions(decoded,number,page,page.images,text_boxes)
                    for region in excluded:builder.coverage['units'].append({**base,'kind':'image','bbox':region,'status':'excluded','reason':'像素无未覆盖变化；不作图像语义理解'})
                need_ocr=bool(regions) or unreliable or (not chars and bool(page.curves))
                if need_ocr:
                    from .ocr import page_events,PageFailure,component_profile
                    ocr_pages+=1
                    try:
                        if 'ocr' not in builder.profile:builder.profile['ocr']=component_profile(config or {})
                        if ocr_pages>50:raise PageFailure('PDF超过50个需OCR页')
                        mixed=[];mixed_tables=[]
                        for table in ready:
                            bounds=box(table.bbox,page)
                            if table not in unreliable_tables and not any(bounds[0]<r[2] and bounds[2]>r[0] and bounds[1]<r[3] and bounds[3]>r[1] for r in regions):continue
                            cells=cell_cache.get(table)
                            if cells is None:cells=native_cells(table,page)
                            first=table.rows[0].cells
                            mixed.append({'bbox':bounds,'xs':[box(rect,page)[0] for rect in first]+[box(first[-1],page)[2]],
                                'ys':[box(row.cells[0],page)[1] for row in table.rows]+[box(table.rows[-1].cells[0],page)[3]],'cells':cells})
                            mixed_tables.append(table)
                        dedup=native_boxes
                        if mixed_tables:
                            dedup=[box(t.bbox,page) for t in ready if t not in mixed_tables]
                            dedup.extend(box((ch['x0'],ch['top'],ch['x1'],ch['bottom']),page) for _,__,kind,line,___ in events if kind=='text' for ch in line['chars'] if str(ch.get('text','')).strip())
                            dedup.extend(rect for table in mixed for fragments in table['cells'].values() for line in fragments for rect in line['glyph_boxes'])
                        recognized,unit=page_events(decoded,number,page,config or {},native_boxes=dedup,regions=regions if not unreliable else None,prepared_image=prepared,deadline=ocr_deadline,native_tables=mixed)
                        if mixed_tables:events=[event for event in events if event[2]!='table' or event[3] not in mixed_tables]
                        events.extend((y*page.height+page.bbox[1],x*page.width+page.bbox[0],kind,value,values) for y,x,kind,value,values in recognized)
                        builder.coverage['units'].append(unit)
                    except PageFailure as exc:
                        partial=True;builder.coverage['errors'].append({'page':number,'method':'ocr','reason':str(exc),'region':'uncovered'})
                        builder.coverage['units'].append({**base,'method':'ocr','status':'failed','reason':str(exc)})
                    finally:
                        if prepared is not None:prepared.close()
                else:builder.coverage['units'].append({**base,'status':'ready' if chars or ready else 'empty'})
                for _,__,kind,value,values in sorted(events,key=lambda event:(event[0],event[1])):
                    if kind=='ocr-text':builder.add(value['text'],value['location'])
                    elif kind=='ocr-table':
                        table=builder.table(value['location'],value['rows'],value['columns'])
                        for cell in value['cells']:
                            location=builder.add(cell['text'],cell['location']) or cell['location']
                            table['cells'].append({**cell,'location':location})
                    elif kind=='text':builder.add(value['text'],{**base,'bbox':box((value['x0'],value['top'],value['x1'],value['bottom']),page)})
                    else:
                        table=builder.table({**base,'bbox':box(value.bbox,page)},len(values),len(values[0]))
                        for ri,row in enumerate(values,1):
                            for ci,text in enumerate(row,1):
                                location={**base,'bbox':box(value.rows[ri-1].cells[ci-1],page)}
                                span=builder.add(text,location) if text is not None else None
                                cell={'row':ri,'column':ci,'text':text,'type':'string' if text is not None else 'unrecognized','row_span':1,'column_span':1,'location':span or location}
                                if text is None:cell['reason']='文字映射不可可靠使用，OCR未完成'
                                table['cells'].append(cell)
                if page.images:builder.coverage['excluded'].append('image_semantics')
                original.close()
        builder.coverage['decoded_bytes']=budget['decoded_bytes']
    if partial and not builder.fragments:raise ValueError('PDF没有可用支持内容；'+str(builder.coverage['errors']))
    return builder.finish('partial' if partial else None)

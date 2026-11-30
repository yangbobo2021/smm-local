"""Worker-only JBIG2 output admission over a fixed, isolated PDF object graph."""
from __future__ import annotations


def image_pdf(width,height,data,globals_data):
    def stream(attrs,raw):
        return b'<< '+attrs+b' /Length '+str(len(raw)).encode()+b' >>\nstream\n'+raw+b'\nendstream'
    image=(f'/Type /XObject /Subtype /Image /Width {width} /Height {height} /BitsPerComponent 1 /ImageMask true /Decode [1 0] /Filter /JBIG2Decode').encode()
    if globals_data is not None:image+=b' /DecodeParms << /JBIG2Globals 6 0 R >>'
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 1 1] /Resources << /XObject << /Raster 5 0 R >> >> /Contents 4 0 R >>',
        stream(b'',b'q /Raster Do Q'),stream(image,data)]
    if globals_data is not None:objects.append(stream(b'',globals_data))
    out=bytearray(b'%PDF-1.7\n');offsets=[]
    for number,value in enumerate(objects,1):
        offsets.append(len(out));out.extend(str(number).encode()+b' 0 obj\n'+value+b'\nendobj\n')
    start=len(out);out.extend(('xref\n0 '+str(len(objects)+1)+'\n0000000000 65535 f \n').encode())
    for offset in offsets:out.extend(('%010d 00000 n \n'%offset).encode())
    out.extend(('trailer\n<< /Size '+str(len(objects)+1)+' /Root 1 0 R >>\nstartxref\n'+str(start)+'\n%%EOF\n').encode())
    return bytes(out)


def raster(stream,data,params,budget,resolve):
    import pypdfium2
    from PIL import Image
    from pdfminer.pdftypes import PDFStream
    from .pdf_images import dimensions,expected_bytes,components
    width,height=dimensions(stream.attrs,resolve)
    packed=((width+7)//8)*height
    # Only the decoded PDF stream output is charged here. Decoder dictionaries
    # and the Gray8 conversion are working memory, under the task RSS/time caps.
    if (resolve(stream.attrs.get('BitsPerComponent',1))!=1
            or (not resolve(stream.attrs.get('ImageMask',False)) and components(stream.attrs.get('ColorSpace'),resolve)!=1)
            or expected_bytes(stream.attrs,resolve)!=packed):
        raise ValueError('JBIG2图像须为单分量1bit样本')
    active=getattr(budget,'jbig2_active',None)
    if active is None:active=budget.jbig2_active=set()
    if id(stream) in active:raise ValueError('JBIG2全局字典循环引用')
    active.add(id(stream))
    try:
        budget.charge(stream,packed)
        global_stream=params.get('JBIG2Globals');global_data=None
        if global_stream is not None:
            if not isinstance(global_stream,PDFStream):raise ValueError('JBIG2全局字典须为流')
            if id(global_stream) in active:raise ValueError('JBIG2全局字典循环引用')
            if type(global_stream).decode is not type(stream).decode:
                raise ValueError('JBIG2全局字典未接入有界解码')
            # Its outer filters are the same bounded guard used by other PDF
            # streams; never give PDFium the original object's arbitrary graph.
            global_data=global_stream.get_data()
        isolated=image_pdf(width,height,data,global_data)
        with pypdfium2.PdfDocument(isolated) as document:
            page=document[0]
            try:
                objects=list(page.get_objects())
                if len(objects)!=1 or not isinstance(objects[0],pypdfium2.PdfImage) or objects[0].get_px_size()!=(width,height):
                    raise ValueError('JBIG2隔离图像身份/尺寸不匹配')
                bitmap=objects[0].get_bitmap(render=False)
                try:
                    if (bitmap.width,bitmap.height)!=(width,height) or bitmap.format!=pypdfium2.raw.FPDFBitmap_Gray or not width<=bitmap.stride<=width+3:
                        raise ValueError('JBIG2原生解码结果尺寸/格式无效')
                    with bitmap.to_pil() as gray:
                        with gray.convert('1',dither=Image.Dither.NONE) as mono:raw=mono.tobytes()
                finally:
                    # All Pillow views are closed before freeing this buffer.
                    bitmap.warn_on_close=False;bitmap.close()
            finally:page.close()
        if len(raw)!=packed:raise ValueError('JBIG2原生解码样本长度不符')
        return raw,dict(stream.attrs)
    finally:active.remove(id(stream))

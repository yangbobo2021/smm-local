"""Source-authored JBIG2 generic-region (MMR) PDFs and independent pixels."""
from io import BytesIO
import struct
from PIL import Image, ImageChops
from document_formats_pdf_security_fixture import image_pdf


def segment(number, kind, body, page=1):
    return struct.pack('>IBBBI', number, kind, 0, page, len(body))+body


def encoded_image(image):
    # TIFF Group4 uses its photometric convention; JBIG2 MMR runs use
    # the opposite bit convention. Encode the inverted binary plane.
    mono=ImageChops.invert(image.convert('1').convert('L')).convert('1');out=BytesIO()
    mono.save(out, format='TIFF', compression='group4', tiffinfo={278:mono.height})
    raw=out.getvalue()
    with Image.open(BytesIO(raw)) as saved:
        assert saved.size==mono.size and saved.tobytes()==mono.tobytes()
        offsets=saved.tag_v2[273];counts=saved.tag_v2[279]
        assert len(offsets)==len(counts)==1
        mmr=raw[offsets[0]:offsets[0]+counts[0]]
    width,height=mono.size
    page=struct.pack('>IIIIBH',width,height,0,0,0,0)
    region=struct.pack('>IIIIBB',width,height,0,0,0,1)+mmr
    # ISO32000 embedded streams omit standalone end-of-page/end-of-file.
    return segment(1,48,page)+segment(2,38,region)


def fixture(image, *, mask=False, invert=False, inline=False):
    width,height=image.size
    params=(b' /ImageMask true' if mask else b'')+(b' /Decode [1 0]' if invert else b'')
    raw=image_pdf(encoded_image(image),width,height,'JBIG2Decode',bits=1,color='DeviceGray',params=params,inline=inline)
    if mask:
        assert raw.count(b'/ColorSpace /DeviceGray')==1
        # Rebuild via the source writer, rather than change byte offsets.
        from document_formats_pdf_security_fixture import pdf_objects, stream
        attrs=(f'/Type /XObject /Subtype /Image /Width {width} /Height {height} /BitsPerComponent 1 /ImageMask true /Filter /JBIG2Decode').encode()+(b' /Decode [1 0]' if invert else b'')
        raw=pdf_objects([b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Count 1 /Kids [3 0 R] >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 240 120] /Resources << /XObject << /Raster 5 0 R >> >> /Contents 4 0 R >>',stream(b'',b'q 240 0 0 120 0 0 cm /Raster Do Q'),stream(attrs,encoded_image(image))])
    return raw

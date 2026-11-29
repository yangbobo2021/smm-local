"""Independent raster grid source, without any SMM processing imports."""
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def scanned_columns(font_path, key, columns, index, *, narrow=False):
    assert columns in (1, 2)
    assert not narrow or columns == 1
    width = 2480 if narrow else 1000
    page_width = width * 240 / 1000
    image = Image.new('RGB', (width, 900), 'white')
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(font_path), 48)
    draw.text((100, 55), key, font=font, fill='black')
    xs = [100, 380] if narrow else ([100, 900] if columns == 1 else [100, 500, 900])
    ys = [250, 390, 530, 670]
    rows = [['Amount'], [str(125 + 121 * index) + '.67'], [str(345 + 111 * index) + '.50']]
    if columns == 2:
        for row, label in zip(rows, ['Code', 'Alpha', 'Beta'], strict=True):
            row.append(label)
    for y in ys:
        draw.line([(xs[0], y), (xs[-1], y)], fill='black', width=3)
    for x in xs:
        draw.line([(x, ys[0]), (x, ys[-1])], fill='black', width=3)
    cells = []
    for r, values in enumerate(rows):
        for c, text in enumerate(values):
            draw.text((xs[c] + 25, ys[r] + 25), text, font=font, fill='black')
            cells.append({'row': r + 1, 'column': c + 1, 'text': text,
                'bbox': [xs[c] / width, ys[r] / 900, xs[c + 1] / width, ys[r + 1] / 900]})
    png = BytesIO(); image.save(png, format='PNG')
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=(page_width, 216), invariant=1, pageCompression=1)
    pdf.drawImage(ImageReader(image), 0, 0, width=page_width, height=216)
    pdf.showPage(); pdf.save(); image.close()
    return output.getvalue(), png.getvalue(), {'key': key, 'width': page_width, 'height': 216,
        'rows': 3, 'columns': columns, 'cells': cells, 'bbox': [xs[0] / width, 250 / 900, xs[-1] / width, 670 / 900],
        'text': '\n'.join([key, *(cell['text'] for cell in cells)])}

"""Source-defined native layouts outside the supported PDF grid contract."""
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth


def complex_pdf(key, kind):
    stream = BytesIO();pdf = canvas.Canvas(stream, pagesize=(360, 720), invariant=1, pageCompression=1)
    truth = {'kind': kind, 'pages': [], 'anchors': [], 'tables': [], 'unsupported': []}
    count = 2 if kind == 'cross-merged' else 1
    for page in range(1, count + 1):
        anchors = []
        def text(value, x, y):
            width = stringWidth(value, 'Helvetica', 10)
            assert x + width < (x + 100 if kind == 'borderless' else 330), 'source anchor crosses its intended region'
            pdf.setFont('Helvetica', 10);pdf.drawString(x, y, value)
            anchor = {'text': value, 'page': page, 'x': x, 'y': y,
                'bbox': [x/360, (720-y-7.93)/720, (x+width)/360, (720-y+2.07)/720]}
            truth['anchors'].append(anchor);anchors.append(anchor)
        text(key + 'Page' + str(page), 30, 680)
        if kind == 'prose':
            text(key + 'FirstProse', 30, 620);text(key + 'SecondProse', 30, 590)
        elif kind == 'borderless':
            for row in range(4):
                for col in range(3): text(key + 'R' + str(row) + 'C' + str(col), 30 + 105*col, 620 - 30*row)
        else:
            truth['unsupported'].append({'page': page, 'bbox': [30/360, 90/720, 330/360, 180/720]})
            # A real merged top row: the internal vertical segment is absent.
            for y in (630, 600, 570, 540): pdf.line(30, y, 330, y)
            for x in (30, 330): pdf.line(x, 540, x, 630)
            pdf.line(180, 540, 180, 600)
            text(key + 'P' + str(page) + 'Merged', 35, 610)
            for row in (1, 2):
                for col in (1, 2): text(key + 'P' + str(page) + 'R' + str(row) + 'C' + str(col), 35 + 150*(col-1), 610 - 30*row)
            if page == 2:
                # A separate complete single-page grid remains fully supported.
                for y in (360, 330, 300): pdf.line(30, y, 330, y)
                for x in (30, 180, 330): pdf.line(x, 300, x, 360)
                cells = []
                for row in (1, 2):
                    for col in (1, 2):
                        value = key + 'Legal' + str(row) + str(col)
                        text(value, 35 + 150*(col-1), 340 - 30*(row-1))
                        cells.append({'row': row, 'column': col, 'text': value,
                            'bbox': [(30+150*(col-1))/360, (360+30*(row-1))/720,
                                     (180+150*(col-1))/360, (390+30*(row-1))/720]})
                truth['tables'].append({'page': page, 'rows': 2, 'columns': 2,
                    'bbox': [30/360, 360/720, 330/360, 420/720], 'cells': cells})
        truth['pages'].append({'page': page, 'anchors': anchors, 'width': 360, 'height': 720})
        pdf.showPage()
    pdf.save();return stream.getvalue(), truth

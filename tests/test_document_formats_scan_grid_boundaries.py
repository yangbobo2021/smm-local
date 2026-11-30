"""A partial interior border must not be collapsed into a single column."""
from io import BytesIO

from PIL import Image, ImageDraw
import pytest

from document_formats_single_column_fixture import scanned_columns
from document_helpers import observe
from smm_local.document_formats.ocr import grids
from test_document_formats_retry import FONT, keep

pytestmark = pytest.mark.skipif(not FONT, reason='requires frozen source font')


def grid_material(partial):
    _, png, truth = scanned_columns(FONT, 'ALPHA', 2, 0)
    with Image.open(BytesIO(png)) as source:
        image = source.convert('RGB')
    if partial:
        # Source row1 spans both columns; subsequent rows retain the divider.
        # It is outside the no-merges contract, not a new 3x1 table.
        ImageDraw.Draw(image).rectangle((497, 253, 503, 387), fill='white')
    return image, truth


@pytest.mark.parametrize('partial', [False, True], ids=['complete-two-column-control', 'partial-interior-border'])
def test_scan_grid_does_not_invent_columns_for_partial_interior_boundaries(partial):
    image, truth = grid_material(partial)
    try:
        png = BytesIO(); image.save(png, format='PNG')
        keep('scan-grid-boundaries/' + str(partial) + '.png', png.getvalue())
        actual = grids(image)
        if partial:
            assert actual == []
        else:
            assert len(actual) == 1
            assert (len(actual[0]['ys']) - 1, len(actual[0]['xs']) - 1) == (truth['rows'], truth['columns'])
        observe('scan-grid-supported-boundary', {'partial_interior_border': partial, 'actual': actual,
            'expected_complete_dimensions': [truth['rows'], truth['columns']]})
    finally:
        image.close()


@pytest.mark.parametrize('pixels', [48, 64, 96])
def test_box_shaped_printed_characters_are_not_invented_as_tables(pixels):
    from PIL import ImageFont
    image = Image.new('RGB', (1000, 400), 'white')
    ImageDraw.Draw(image).text((100, 70), '田回日口', font=ImageFont.truetype(FONT, pixels), fill='black')
    try:
        png = BytesIO(); image.save(png, format='PNG')
        keep('scan-grid-boundaries/glyph-' + str(pixels) + '.png', png.getvalue())
        actual = grids(image)
        assert actual == []
        observe('scan-glyph-not-a-table', {'source_text': '田回日口', 'font_pixels': pixels, 'actual': actual})
    finally:
        image.close()


def test_clear_single_cell_frame_with_printed_content_is_retained():
    from PIL import ImageFont
    image = Image.new('RGB', (1000, 900), 'white')
    draw = ImageDraw.Draw(image)
    draw.rectangle((100, 250, 380, 390), outline='black', width=3)
    draw.text((125, 275), 'ALPHA', font=ImageFont.truetype(FONT, 48), fill='black')
    try:
        png = BytesIO(); image.save(png, format='PNG')
        keep('scan-grid-boundaries/single-cell-frame.png', png.getvalue())
        actual = grids(image)
        assert len(actual) == 1 and (len(actual[0]['ys']) - 1, len(actual[0]['xs']) - 1) == (1, 1)
        observe('scan-single-cell-frame', {'source_text': 'ALPHA', 'expected_dimensions': [1, 1], 'actual': actual})
    finally:
        image.close()

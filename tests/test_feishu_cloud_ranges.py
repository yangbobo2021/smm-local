"""Source layout normalization accepts known ranges and rejects bad bounds."""
import pytest
from smm_local.feishu_cloud import a1_box


@pytest.mark.parametrize('text,box',[
    ('B2:D4',(2,5,2,5)),('$AA$1:$AB$2',(1,3,27,29)),
    ('3:5',(3,6,1,31)),('C:F',(1,11,3,7)),('A1',(1,2,1,2)),
])
def test_declared_range_geometry(text,box):
    assert a1_box(text,10,30)==dict(zip(('row_start','row_end','column_start','column_end'),box))


@pytest.mark.parametrize('bad',['A0','A11','AE1','B3:A2','3:2','AA:Z','A1:B2:C3','not a range','A1!B2'])
def test_invalid_or_outside_source_geometry_rejected(bad):
    with pytest.raises(ValueError):a1_box(bad,10,30)

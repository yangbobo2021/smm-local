"""A space before a parenthesized reference is Excel's intersection operator."""
import pytest

from test_document_formats_shared_formulas import test_shared_formulas_preserve_tokens_and_translate_all_reference_forms as check_shared_formula
from test_hub_documents_contracts import w


@pytest.mark.parametrize('owner', ['local', 'hub'])
def test_shared_formula_intersection_moves_the_left_cell_reference(w, owner):
    check_shared_formula(w, owner, 'intersection', 'SUM(A1 (A1:A2))',
        ('SUM(B1 (B1:B2))', 'SUM(A2 (A2:A3))', 'SUM(B2 (B2:B3))'))

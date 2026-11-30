"""Independent shared-formula originals and literal per-coordinate truth."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET

from document_formats_xlsx_fixture import S, R, P, C, xlsx_fixture


# B1 is the master; the three expectations are C1, B2, C2 respectively.
FORMULAS = [
    ('qualified', 'Q1!A1', ('Q1!B1', 'Q1!A2', 'Q1!B2')),
    ('three_d', 'SUM(Q1:Q2!A1)', ('SUM(Q1:Q2!B1)', 'SUM(Q1:Q2!A2)', 'SUM(Q1:Q2!B2)')),
    ('structured', 'SUM(Table1[A1])', ('SUM(Table1[A1])',) * 3),
    ('columns', 'SUM(A:A)', ('SUM(B:B)', 'SUM(A:A)', 'SUM(B:B)')),
    ('rows', 'SUM(1:1)', ('SUM(1:1)', 'SUM(2:2)', 'SUM(2:2)')),
    ('quoted', "'Q1'!A1", ("'Q1'!B1", "'Q1'!A2", "'Q1'!B2")),
    ('ordinary', 'SUM(A1,$A1,A$1,$A$1)',
     ('SUM(B1,$A1,B$1,$A$1)', 'SUM(A2,$A2,A$1,$A$1)', 'SUM(B2,$A2,B$1,$A$1)')),
    ('mixed_ranges', 'SUM($A:B,1:$2)',
     ('SUM($A:C,1:$2)', 'SUM($A:B,2:$2)', 'SUM($A:C,2:$2)')),
    ('mixed_tokens', 'IF(A1="Q1!A1 [A1]",SUM(Q1!A1,Table1[[#Data],[A1]],A:A,1:1),LOG10(A1))',
     ('IF(B1="Q1!A1 [A1]",SUM(Q1!B1,Table1[[#Data],[A1]],B:B,1:1),LOG10(B1))',
      'IF(A2="Q1!A1 [A1]",SUM(Q1!A2,Table1[[#Data],[A1]],A:A,2:2),LOG10(A2))',
      'IF(B2="Q1!A1 [A1]",SUM(Q1!B2,Table1[[#Data],[A1]],B:B,2:2),LOG10(B2))')),
]


def shared_formula_input(key, formula, followers):
    raw, _ = xlsx_fixture(key)
    with ZipFile(BytesIO(raw)) as z:
        parts = {name: z.read(name) for name in z.namelist()}
    workbook = ET.fromstring(parts['xl/workbook.xml'])
    sheets = workbook.find('{' + S + '}sheets')
    sheets[1].set('name', 'Q1')
    sheets[2].set('name', 'Q2')
    parts['xl/workbook.xml'] = ET.tostring(workbook, encoding='utf-8')
    sheet = ET.fromstring(parts['xl/worksheets/sheet1.xml'])
    truth = dict(zip(['B1', 'C1', 'B2', 'C2'], [formula, *followers]))
    for ordinal, (coordinate, text) in enumerate(truth.items(), 101):
        row_number = coordinate[1:]
        row = sheet.find('.//{' + S + '}row[@r="' + row_number + '"]')
        cell = row.find('{' + S + '}c[@r="' + coordinate + '"]')
        if cell is None:
            cell = ET.SubElement(row, '{' + S + '}c')
        cell.clear()
        cell.set('r', coordinate)
        attributes = {'t': 'shared', 'si': '0'}
        if coordinate == 'B1':
            attributes['ref'] = 'B1:C2'
        node = ET.SubElement(cell, '{' + S + '}f', attributes)
        if coordinate == 'B1':
            node.text = formula
        # Deliberately distinct stored caches; the reader must not recalculate.
        ET.SubElement(cell, '{' + S + '}v').text = str(ordinal)
    for number, value in [(10, 'A1'), (11, '41'), (12, '42')]:
        row = ET.SubElement(sheet.find('{' + S + '}sheetData'), '{' + S + '}row', {'r': str(number)})
        cell = ET.SubElement(row, '{' + S + '}c', {'r': 'A' + str(number)})
        if number == 10:
            cell.set('t', 'inlineStr')
            ET.SubElement(ET.SubElement(cell, '{' + S + '}is'), '{' + S + '}t').text = value
        else:
            ET.SubElement(cell, '{' + S + '}v').text = value
    table_parts = ET.SubElement(sheet, '{' + S + '}tableParts', {'count': '1'})
    ET.SubElement(table_parts, '{' + S + '}tablePart', {'{' + R + '}id': 'actualTable'})
    parts['xl/worksheets/sheet1.xml'] = ET.tostring(sheet, encoding='utf-8')
    parts['xl/worksheets/_rels/sheet1.xml.rels'] = ('<Relationships xmlns="' + P + '"><Relationship Id="actualTable" Type="' + R + '/table" Target="../tables/table1.xml"/></Relationships>').encode()
    parts['xl/tables/table1.xml'] = ('<table xmlns="' + S + '" id="1" name="Table1" displayName="Table1" ref="A10:A12" totalsRowShown="0"><autoFilter ref="A10:A12"/><tableColumns count="1"><tableColumn id="1" name="A1"/></tableColumns></table>').encode()
    types = ET.fromstring(parts['[Content_Types].xml'])
    ET.SubElement(types, '{' + C + '}Override', {'PartName': '/xl/tables/table1.xml', 'ContentType': 'application/vnd.openxmlformats-officedocument.spreadsheetml.table+xml'})
    parts['[Content_Types].xml'] = ET.tostring(types, encoding='utf-8')
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as z:
        for name, value in parts.items():
            z.writestr(name, value)
    return output.getvalue(), truth

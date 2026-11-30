"""Finite source-defined G13 OPC mutations; no product parser imports."""
from copy import deepcopy
from io import BytesIO
import stat
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from document_formats_fixtures import docx_fixture, R
from document_formats_xlsx_fixture import xlsx_fixture


def unpack(raw):
    with ZipFile(BytesIO(raw)) as archive:return {name:archive.read(name) for name in archive.namelist()}


def packed(files,extra=None):
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as archive:
        for name,raw in files.items():archive.writestr(name,raw.encode() if isinstance(raw,str) else raw)
        if extra is not None:
            name,raw,link=extra
            # ZipInfo(name) normalizes os.sep on Windows. Preserve the source
            # witness verbatim so the parser actually receives the unsafe name.
            info=ZipInfo(name);info.filename=info.orig_filename=name
            if link:
                info.create_system=3;info.external_attr=(stat.S_IFLNK|0o777)<<16
            archive.writestr(info,raw)
    result=out.getvalue()
    if extra is not None:
        with ZipFile(BytesIO(result)) as archive:
            assert archive.infolist()[-1].orig_filename==extra[0], 'security witness path was normalized'
    return result


def word_cases(owner,canary,url):
    key='G13'+owner.upper();raw,truth=docx_fixture(key);base=unpack(raw)
    def altered(label,files=None,extra=None,diagnostic=(),format='docx'):
        return {'label':label,'format':format,'raw':packed(files or base,extra),
            'diagnostic':diagnostic,'status':'failed'}
    cases=[]
    if owner=='local':
        files=deepcopy(base)
        files['[Content_Types].xml']=files['[Content_Types].xml'].replace(
            b'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml',
            b'application/vnd.ms-word.document.macroEnabled.main+xml')
        assert not any('vbaproject' in n.lower() for n in files)
        cases.append(altered('macro-type-only',files,diagnostic=('宏',)))
        for label,name in [('zip-dotdot','../G13_ESCAPE_MARKER'),('zip-drive','C:/G13_ESCAPE_MARKER'),
            ('zip-backslash','outside\\G13_ESCAPE_MARKER')]:
            cases.append(altered(label,extra=(name,b'inert escape marker',False),diagnostic=('容器成员路径',)))
        files=deepcopy(base)
        doc=files['word/document.xml'].decode()
        declaration='<!DOCTYPE w:document [<!ENTITY g13 SYSTEM '+quoteattr(canary.as_uri())+'>]>'
        files['word/document.xml']=(declaration+doc.replace(escape(truth['words'][0]),'&g13;',1)).encode()
        assert b'&g13;' in files['word/document.xml']
        cases.append(altered('main-file-xxe',files,diagnostic=('外部实体/DTD',)))
        files=deepcopy(base);del files['word/document.xml']
        cases.append(altered('missing-main-part',files,diagnostic=('目标缺失','缺少OOXML')))
        cases.append({'label':'truncated-zip','format':'docx','raw':raw[:len(raw)//2],
            'diagnostic':('损坏','不支持的OOXML'),'status':'failed'})
        book,_=xlsx_fixture(key+'TYPE')
        cases.append({'label':'xlsx-named-docx','format':'docx','raw':book,
            'diagnostic':('内容类型不符',),'status':'failed'})
        cases.append({'label':'opc-named-pdf','format':'pdf','raw':raw,
            'diagnostic':('PDF',),'status':'failed'})
    else:
        cases.append(altered('macro-member-only',extra=('word/vbaProject.bin',b'INERT no executable code',False),diagnostic=('宏',)))
        cases.append(altered('zip-symlink',extra=('linked-canary',str(canary).encode(),True),diagnostic=('容器成员路径',)))
        different=base['word/document.xml'].replace(truth['words'][0].encode(),b'G13_DUPLICATE_ALTERNATE')
        cases.append(altered('zip-duplicate-main',extra=('word/document.xml',different,False),diagnostic=('容器成员路径',)))
        files=deepcopy(base)
        files['unused.xml']=('<!DOCTYPE unused [<!ENTITY remote SYSTEM '+quoteattr(url+'/unused-xxe')+
            '>]><unused>&remote;</unused>').encode()
        cases.append(altered('unused-xml-http-xxe',files,diagnostic=('外部实体/DTD',)))
        book,_=xlsx_fixture(key+'REQUIRED');files=unpack(book)
        files['xl/_rels/workbook.xml.rels']=files['xl/_rels/workbook.xml.rels'].replace(
            b'Target="worksheets/sheet1.xml"',('Target='+quoteattr(url+'/required-worksheet')).encode(),1)
        assert b'TargetMode="External"' not in files['xl/_rels/workbook.xml.rels']
        cases.append(altered('required-http-target',files,diagnostic=('外部或不安全OOXML关系',),format='xlsx'))
        files=deepcopy(base)
        files['_rels/.rels']=files['_rels/.rels'].replace(b'Target="word/document.xml"',
            b'Target="word/document.xml" TargetMode="External"')
        cases.append(altered('required-relative-external-flag',files,diagnostic=('外部或不安全OOXML关系',)))
    return cases


def ignored_external_word(canary,url):
    raw,truth=docx_fixture('G13IGNOREDEXTERNAL');files=unpack(raw)
    relationships=files['word/_rels/document.xml.rels'].decode()
    extra='<Relationship Id="ignored-header" Type="'+R+'/header" TargetMode="External" Target='+quoteattr(canary.as_uri())+'/>'
    extra+='<Relationship Id="visible-link" Type="'+R+'/hyperlink" TargetMode="External" Target='+quoteattr(url+'/hyperlink')+'/>'
    files['word/_rels/document.xml.rels']=relationships.replace('</Relationships>',extra+'</Relationships>')
    word='G13ExternalVisible'
    node='<w:p><w:hyperlink r:id="visible-link"><w:r><w:t>'+word+'</w:t></w:r></w:hyperlink></w:p>'
    files['word/document.xml']=files['word/document.xml'].decode().replace('<w:sectPr>',node+'<w:sectPr>')
    truth['words'].insert(12,word);truth['body_order'].append(word)
    truth['anchors'].append({'text':word,'part':'word/document.xml','path':'body/paragraph[6]'})
    return packed(files),truth


def file_dde_workbook(canary):
    raw,truth=xlsx_fixture('G13INERTFORMULA',formula_url=canary.as_uri());files=unpack(raw)
    formula='DDE("SMM008_INERT_APPLICATION","INERT_TOPIC","INERT_ITEM")'
    node='<row r="4"><c r="D4"><f>'+escape(formula)+'</f></c></row>'
    files['xl/worksheets/sheet1.xml']=files['xl/worksheets/sheet1.xml'].decode().replace('</sheetData>',node+'</sheetData>')
    truth['sheets']['Main']['D4']={'text':'='+formula+' [cache: missing]','type':'formula',
        'formula':formula,'cache':{'status':'missing','value':None,'freshness':'unknown'}}
    return packed(files),truth

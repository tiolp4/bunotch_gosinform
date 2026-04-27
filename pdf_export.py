"""pdf_export.py — генерация PDF из документа отчётности."""

import io
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
import os

# ─── Шрифты (встроенные если нет кириллицы) ──────────────────────────────────
def _register_fonts():
    """Попытка зарегистрировать DejaVu (есть на большинстве Linux/Windows)."""
    candidates = [
        # Linux
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        # Windows
        r'C:\Windows\Fonts\arial.ttf',
        r'C:\Windows\Fonts\arialbd.ttf',
        # рядом со скриптом
        os.path.join(os.path.dirname(__file__), 'DejaVuSans.ttf'),
    ]
    # DejaVu
    for path in candidates:
        if 'DejaVu' in path and os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont('DejaVu', path.replace('-Bold','').replace('Bold','')))
                bold = path.replace('DejaVuSans.ttf','DejaVuSans-Bold.ttf')
                if os.path.exists(bold):
                    pdfmetrics.registerFont(TTFont('DejaVu-Bold', bold))
                    pdfmetrics.registerFontFamily('DejaVu', normal='DejaVu', bold='DejaVu-Bold')
                return 'DejaVu', 'DejaVu-Bold'
            except Exception:
                pass
    # Arial (Windows)
    arial     = r'C:\Windows\Fonts\arial.ttf'
    arial_bd  = r'C:\Windows\Fonts\arialbd.ttf'
    if os.path.exists(arial):
        try:
            pdfmetrics.registerFont(TTFont('Arial', arial))
            if os.path.exists(arial_bd):
                pdfmetrics.registerFont(TTFont('Arial-Bold', arial_bd))
                pdfmetrics.registerFontFamily('Arial', normal='Arial', bold='Arial-Bold')
            return 'Arial', 'Arial-Bold'
        except Exception:
            pass
    return 'Helvetica', 'Helvetica-Bold'


FONT, FONT_BOLD = _register_fonts()

# ─── Цвета ────────────────────────────────────────────────────────────────────
C_HEADER  = colors.HexColor('#3b7dd8')
C_SUBHEAD = colors.HexColor('#ebf2ff')
C_ROW_ALT = colors.HexColor('#f7f9fd')
C_LINE    = colors.HexColor('#e2e8f0')
C_TEXT    = colors.HexColor('#1c2b4a')
C_MUTED   = colors.HexColor('#6b7a96')


def _style(name, **kw):
    s = ParagraphStyle(name, fontName=kw.pop('font', FONT), **kw)
    return s


def generate_pdf(doc, REPORT_SECTIONS, flatten_for_display, label_fn, fmt_period, org_name_fn, inn_fn) -> bytes:
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18*mm, rightMargin=18*mm,
        topMargin=18*mm, bottomMargin=18*mm,
        title=org_name_fn(doc),
    )

    W = A4[0] - 36*mm   # usable width

    # ── Styles ────────────────────────────────────────────────────────────────
    sTitle   = _style('Title',   font=FONT_BOLD, fontSize=13, textColor=C_TEXT,  spaceAfter=2)
    sMeta    = _style('Meta',    font=FONT,      fontSize=8,  textColor=C_MUTED, spaceAfter=1)
    sSecHdr  = _style('SecHdr',  font=FONT_BOLD, fontSize=9,  textColor=colors.white)
    sSubHdr  = _style('SubHdr',  font=FONT_BOLD, fontSize=7.5,textColor=C_HEADER, spaceBefore=2)
    sLabel   = _style('Label',   font=FONT,      fontSize=8.5,textColor=C_MUTED)
    sValue   = _style('Value',   font=FONT_BOLD, fontSize=8.5,textColor=C_TEXT,  alignment=TA_RIGHT)

    story = []

    # ── Header ────────────────────────────────────────────────────────────────
    d = doc.get('dokument', {})
    org  = org_name_fn(doc)
    inn  = inn_fn(doc)
    god  = d.get('otchetgod','—')
    per  = fmt_period(d.get('period',''))
    date = d.get('datadok','—')
    knd  = d.get('knd','—')

    story.append(Paragraph(org, sTitle))
    story.append(Paragraph(
        f'ИНН {inn}  •  Год: {god}  •  Период: {per}  •  Дата: {date}  •  КНД: {knd}  •  '
        f'Прог.: {doc.get("vers_prog","")}',
        sMeta
    ))
    story.append(Paragraph(doc.get('id_faila',''), _style('id', font=FONT, fontSize=6.5, textColor=C_MUTED)))
    story.append(HRFlowable(width='100%', thickness=1, color=C_LINE, spaceAfter=8))

    # ── Sections ──────────────────────────────────────────────────────────────
    for _, tl_key, title in REPORT_SECTIONS:
        sec_data = d.get(tl_key)
        if sec_data is None:
            continue

        rows = flatten_for_display(sec_data)
        if not rows:
            continue

        table_data = []
        for row in rows:
            if row[0] == '__section__':
                table_data.append(('__sub__', row[1]))
            else:
                v = row[2]
                if v is None or v == '':
                    v_str = '—'
                elif isinstance(v, (int, float)):
                    try:
                        v_str = f'{int(v):,}'.replace(',', '\u00a0')
                    except Exception:
                        v_str = str(v)
                else:
                    v_str = str(v)
                table_data.append((row[1], v_str))

        if not table_data:
            continue

        # Section header row
        sec_header_table = Table(
            [[Paragraph(title, sSecHdr)]],
            colWidths=[W], rowHeights=[16]
        )
        sec_header_table.setStyle(TableStyle([
            ('BACKGROUND',  (0,0), (-1,-1), C_HEADER),
            ('LEFTPADDING',  (0,0), (-1,-1), 8),
            ('RIGHTPADDING', (0,0), (-1,-1), 8),
            ('TOPPADDING',   (0,0), (-1,-1), 3),
            ('BOTTOMPADDING',(0,0), (-1,-1), 3),
            ('ROUNDEDCORNERS', [4, 4, 0, 0]),
        ]))

        # Data table
        tbl_rows = []
        tbl_styles = [
            ('FONTNAME',     (0,0), (-1,-1), FONT),
            ('FONTSIZE',     (0,0), (-1,-1), 8),
            ('TEXTCOLOR',    (0,0), (0,-1),  C_MUTED),
            ('TEXTCOLOR',    (1,0), (1,-1),  C_TEXT),
            ('TOPPADDING',   (0,0), (-1,-1), 4),
            ('BOTTOMPADDING',(0,0), (-1,-1), 4),
            ('LEFTPADDING',  (0,0), (-1,-1), 8),
            ('RIGHTPADDING', (0,0), (-1,-1), 8),
            ('LINEBELOW',    (0,0), (-1,-2), 0.4, C_LINE),
            ('ALIGN',        (1,0), (1,-1),  'RIGHT'),
            ('FONTNAME',     (1,0), (1,-1),  FONT_BOLD),
        ]

        for i, item in enumerate(table_data):
            if item[0] == '__sub__':
                tbl_rows.append([Paragraph(item[1], sSubHdr), ''])
                tbl_styles += [
                    ('BACKGROUND',   (0,i), (-1,i), C_SUBHEAD),
                    ('SPAN',         (0,i), (1,i)),
                    ('FONTNAME',     (0,i), (-1,i), FONT_BOLD),
                    ('FONTSIZE',     (0,i), (-1,i), 7.5),
                    ('TEXTCOLOR',    (0,i), (-1,i), C_HEADER),
                ]
            else:
                if i % 2 == 0:
                    tbl_styles.append(('BACKGROUND', (0,i), (-1,i), C_ROW_ALT))
                tbl_rows.append([
                    Paragraph(item[0], sLabel),
                    Paragraph(item[1], sValue),
                ])

        if not tbl_rows:
            continue

        data_table = Table(tbl_rows, colWidths=[W*0.62, W*0.38])
        data_table.setStyle(TableStyle(tbl_styles))

        story.append(KeepTogether([sec_header_table, data_table]))
        story.append(Spacer(1, 8))

    # ── Footer via onPage ─────────────────────────────────────────────────────
    def add_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont(FONT, 7)
        canvas.setFillColor(C_MUTED)
        canvas.drawString(18*mm, 10*mm, f'Сформировано автоматически  •  {org}  •  ИНН {inn}')
        canvas.drawRightString(A4[0]-18*mm, 10*mm, f'Стр. {doc_obj.page}')
        canvas.restoreState()

    pdf.build(story, onFirstPage=add_footer, onLaterPages=add_footer)
    return buf.getvalue()
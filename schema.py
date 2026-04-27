"""
schema.py — parse XSD, extract labels, provide transliteration.
"""

import re
from xml.etree import ElementTree as ET

# ─── Transliteration table (ГОСТ 7.79) ────────────────────────────────────────
_TRANSLIT = {
    'А':'A','Б':'B','В':'V','Г':'G','Д':'D','Е':'E','Ё':'Yo','Ж':'Zh',
    'З':'Z','И':'I','Й':'Y','К':'K','Л':'L','М':'M','Н':'N','О':'O',
    'П':'P','Р':'R','С':'S','Т':'T','У':'U','Ф':'F','Х':'Kh','Ц':'Ts',
    'Ч':'Ch','Ш':'Sh','Щ':'Shch','Ъ':'','Ы':'Y','Ь':'','Э':'E','Ю':'Yu',
    'Я':'Ya',
    'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo','ж':'zh',
    'з':'z','и':'i','й':'y','к':'k','л':'l','м':'m','н':'n','о':'o',
    'п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'kh','ц':'ts',
    'ч':'ch','ш':'sh','щ':'shch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu',
    'я':'ya',
}

def translit(text: str) -> str:
    """Russian → Latin, then snake_case."""
    result = ''.join(_TRANSLIT.get(c, c) for c in text)
    # replace non-alnum with underscore
    result = re.sub(r'[^a-zA-Z0-9]+', '_', result)
    result = result.strip('_').lower()
    return result or 'field'


# ─── XSD label extraction ──────────────────────────────────────────────────────
_XS = 'http://www.w3.org/2001/XMLSchema'

def _first_doc(el):
    ann = el.find(f'{{{_XS}}}annotation')
    if ann is None:
        return None
    docs = ann.findall(f'{{{_XS}}}documentation')
    for d in docs:
        if d.text and d.text.strip():
            return d.text.strip()
    return None


def load_labels(xsd_path: str) -> dict:
    """
    Returns dict: russian_name -> human label (from xs:documentation).
    Covers both elements and attributes.
    """
    with open(xsd_path, 'rb') as f:
        raw = f.read().decode('windows-1251')
    # strip encoding decl so ET can parse as UTF-8
    raw = raw.replace('encoding="windows-1251"', 'encoding="utf-8"')
    root = ET.fromstring(raw.encode('utf-8'))

    labels = {}
    for tag in ('element', 'attribute'):
        for el in root.iter(f'{{{_XS}}}{tag}'):
            name = el.get('name')
            if not name:
                continue
            doc = _first_doc(el)
            if doc and name not in labels:
                labels[name] = doc
    return labels


def build_translit_map(labels: dict) -> dict:
    """Returns dict: transliterated_name -> human label."""
    return {translit(k): v for k, v in labels.items()}


# ─── Report section registry ──────────────────────────────────────────────────
# Maps Russian XML element name → (transliterated key, display title)
REPORT_SECTIONS = [
    ('СвНП',          'sv_np',         'Сведения об организации'),
    ('СвАудит',       'sv_audit',      'Сведения об аудиторской организации'),
    ('Подписант',     'podpisant',      'Подписант'),
    ('Баланс',        'balans',         'Бухгалтерский баланс (ОКУД 0710001)'),
    ('ФинРез',        'fin_rez',        'Отчёт о финансовых результатах (ОКУД 0710002)'),
    ('ЦелИсп',        'tsel_isp',       'Отчёт о целевом использовании средств (ОКУД 0710003)'),
    ('ОтчетИзмКап',   'otchet_izm_kap','Отчёт об изменениях капитала (ОКУД 0710004)'),
    ('ДвижениеДен',   'dvizhenie_den', 'Отчёт о движении денежных средств (ОКУД 0710005)'),
    ('Пояснения',     'poyasneniya',   'Пояснения'),
    ('АудитЗакл',     'audit_zakl',    'Аудиторское заключение'),
]

RU_TO_TRANSLIT = {ru: tl for ru, tl, _ in REPORT_SECTIONS}

"""app.py — Flask web app for NO_BUHOTCH reports viewer."""

import os, json, tempfile
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from bson import json_util
import storage
from pdf_export import generate_pdf
from schema import load_labels, build_translit_map, REPORT_SECTIONS
from parser import parse_file

_CONF_FILE = os.path.join(os.path.dirname(__file__), '.buhotch_conf.json')

def _load_conf():
    try:
        return json.load(open(_CONF_FILE))
    except Exception:
        return {}

def _save_conf(conf):
    try:
        json.dump(conf, open(_CONF_FILE, 'w'))
    except Exception:
        pass

def get_mongo_uri():
    return os.environ.get('MONGO_URI') or _load_conf().get('mongo_uri') or 'mongodb://localhost:27017'

def get_db_name():
    return os.environ.get('DB_NAME') or _load_conf().get('db_name') or 'buhotch'

XSD_PATH = os.environ.get('XSD_PATH', os.path.join(os.path.dirname(__file__), 'NO_BUHOTCH_1_105_00_05_10_01.xsd'))

app = Flask(__name__)
app.secret_key = 'buhotch-secret-2025'

# init storage on startup
with app.app_context():
    backend = storage.init_storage(get_mongo_uri(), get_db_name())
    print(f'Storage backend: {backend}')

_labels_tl = {}
def ensure_labels():
    global _labels_tl
    if not _labels_tl and os.path.exists(XSD_PATH):
        _labels_tl = build_translit_map(load_labels(XSD_PATH))

_FALLBACK = {
    # ... существующие ...

    # Баланс — Пассив
    'kaprez':           'Капитал и резервы',
    'dolgosrobyaz':     'Долгосрочные обязательства',
    'kratkosrobyaz':    'Краткосрочные обязательства',
    'zaemsredstv':      'Заёмные средства',
    'kreditszadolzh':   'Кредиторская задолженность',
    'otloznalobyaz':    'Отложенные налоговые обязательства',
    'prochobyas':       'Прочие обязательства',
    'ustkapital':       'Уставный капитал',
    'neraspprb':        'Нераспределённая прибыль (непокрытый убыток)',

    # ОтчетИзмКап
    'dvizhenkap':       'Движение капитала',
    'kap31dekpred':     'Капитал на 31 декабря предшествующего года',
    'kap31dek':         'На 31 декабря отчётного периода',
    'predgod':          'Предыдущий год',
    'otchetgod':        'Отчётный год',
    'uvelichkapital':   'Увеличение капитала',
    'uvelichkapvs':     'Итого увеличение капитала',
    'umenkapital':      'Уменьшение капитала',
    'umenkapvs':        'Итого уменьшение капитала',
    'chistprib':        'Чистая прибыль (убыток)',
    'korrekt':          'Корректировки',
    'korrizmuchpol':    'Корректировки: изменение учётной политики',
    'kapitvs':          'Капитал, всего',
    'dokorrekt':        'До корректировки',
    'poslekorrekt':     'После корректировки',
    'chistaktiv':       'Чистые активы',
    'na31dekotch':      'На 31 декабря отчётного года',
    'na31dekpred':      'На 31 декабря предыдущего года',
    'na31dekprpred':    'На 31 декабря года, предшествующего предыдущему',
    'izmkapchistpr':    'Изменение за счёт чистой прибыли (убытка)',
    'izmkapinfakt':     'Изменение вследствие инфляции',
    'okved':         'ОКВЭД',
    'neraspprib':    'Нераспределённая прибыль (непокрытый убыток)',


    # ДвижениеДен
    'tekoper':          'Текущие операции',
    'invoper':          'Инвестиционные операции',
    'finoper':          'Финансовые операции',
    'postup':           'Поступления',
    'platezhi':         'Платежи',
    'prochpostup':      'Прочие поступления',

    # Общие
    'okved2':           'ОКВЭД2',
    'okud':             'Код формы по ОКУД',
    'okpo':             'Организация (по ОКПО)',
    'okopf':            'Организационно-правовая форма (по ОКОПФ)',
    'okfs':             'Форма собственности (по ОКФС)',
    'okei':             'Единица измерения (по ОКЕИ)',
    'sumotch':          'На отчётную дату',
    'sumprdshch':       'На 31 декабря предыдущего года',
    'sumprdshv':        'На 31 декабря позапрошлого года',
    'sumpred':          'За предыдущий период',
    'itog':             'Итого',
    'poyasneniya':      'Пояснения',
}

def label(key: str) -> str:
    ensure_labels()
    found = _labels_tl.get(key) or _FALLBACK.get(key)
    if found:
        return found
    k = key.lower()
    # паттерны
    if 'vpispokas' in k:  return 'Вписываемый показатель'
    if k.startswith('na31dekotch'):  return 'На 31 декабря отчётного года'
    if k.startswith('na31dekpred') and 'pr' in k: return 'На 31 декабря года, предшеств. предыдущему'
    if k.startswith('na31dekpred'):  return 'На 31 декабря предыдущего года'
    if 'sumotch' in k:   return 'На отчётную дату'
    if 'sumprdshch' in k or ('sumprd' in k and 'shv' not in k): return 'На 31 декабря предыдущего года'
    if 'sumprdshv' in k: return 'На 31 декабря позапрошлого года'
    if 'sumpred' in k:   return 'За предыдущий период'
    if 'itog' in k:      return 'Итого'
    if 'ostatn' in k:    return 'Остаток на начало периода'
    if 'ostatk' in k:    return 'Остаток на конец периода'
    # последний фолбэк — убрать транслит, вернуть читаемо
    import re
    words = re.sub(r'([a-z])([A-Z])', r'\1 \2', key).replace('_', ' ')
    return words[0].upper() + words[1:] if words else key

def _fmt_period(p):
    m = {3:'I квартал',6:'Полугодие',9:'9 месяцев',34:'Год'}
    try: return m.get(int(p), str(p))
    except: return str(p)

def _org_name(doc):
    try: return doc['dokument']['sv_np']['npyul']['naimorg']
    except: return '—'

def _inn(doc):
    try: return str(doc['dokument']['sv_np']['npyul']['innyul'])
    except: return '—'

def flatten_for_display(data, prefix='') -> list:
    rows = []
    if not isinstance(data, dict):
        rows.append(('__value__', prefix, data))
        return rows

    for k, v in data.items():
        if k.startswith('_'):
            continue
        full_key = f'{prefix}.{k}' if prefix else k
        lbl = label(k)

        if isinstance(v, dict):
            child_rows = flatten_for_display(v, full_key)
            # Если дочерние строки — только значения, найди главное
            only_values = all(r[0] == '__value__' for r in child_rows)
            primary = v.get('sumotch') or v.get('sumotchperiod') or v.get('sumotchgod')

            if only_values and primary is not None:
                # Показать секцию как строку с главным значением
                rows.append(('__value__', lbl, primary))
                # Остальные значения (предыдущие периоды) — как подстроки
                for cr in child_rows:
                    if cr[2] != primary:
                        rows.append(('__value__', f'  ↳ {cr[1]}', cr[2]))
            else:
                rows.append(('__section__', lbl, full_key))
                rows.extend(child_rows)

        elif isinstance(v, list):
            for i, item in enumerate(v):
                rows.append(('__section__', f'{lbl} [{i+1}]', f'{full_key}[{i}]'))
                if isinstance(item, dict):
                    rows.extend(flatten_for_display(item, f'{full_key}[{i}]'))
                else:
                    rows.append(('__value__', lbl, item))
        else:
            rows.append(('__value__', lbl, v))

    return rows

@app.context_processor
def inject_globals():
    return {
        'mongo_uri':   get_mongo_uri(),
        'db_name':     get_db_name(),
        'storage_backend': storage.get_backend(),
    }

@app.route('/')
def spa():
    with open(os.path.join(app.template_folder, 'react_app.html'), 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/report/<path:report_id>/pdf')
def export_pdf(report_id):
    from flask import send_file
    import io
    doc = storage.find_one(report_id)
    if doc is None:
        flash('Отчёт не найден', 'warning')
        return redirect(url_for('index'))
    buf = generate_pdf(doc, REPORT_SECTIONS, flatten_for_display, label, _fmt_period, _org_name, _inn)
    return send_file(io.BytesIO(buf), mimetype='application/pdf',
                     as_attachment=True,
                     download_name=f"{doc.get('id_faila','report')}.pdf")

@app.route('/report/<path:report_id>')
def detail(report_id):
    try:
        doc = storage.find_one(report_id)
        if doc is None:
            flash('Отчёт не найден', 'warning')
            return redirect(url_for('index'))
    except Exception as e:
        flash(f'Ошибка: {e}', 'danger')
        return redirect(url_for('index'))

    d = doc.get('dokument', {})
    sections = []
    for _, tl_key, title in REPORT_SECTIONS:
        sec = d.get(tl_key)
        if sec is not None:
            sections.append({'key': tl_key, 'title': title,
                             'rows': flatten_for_display(sec)})
    return render_template('detail.html',
        doc=doc, org=_org_name(doc), inn=_inn(doc),
        god=d.get('otchetgod','—'), period=_fmt_period(d.get('period','')),
        data_dok=d.get('datadok','—'), knd=d.get('knd','—'),
        sections=sections, id_faila=doc.get('id_faila',''),
        vers_prog=doc.get('vers_prog',''), vers_form=doc.get('vers_form',''),
    )

@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        ok = 0
        for f in request.files.getlist('xml_files'):
            if not f.filename: continue
            suffix = os.path.splitext(f.filename)[1]
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
            tmp_path = tmp.name
            tmp.close()  # закрыть до использования — нужно на Windows
            f.save(tmp_path)
            try:
                doc = parse_file(tmp_path)
                storage.upsert(doc)
                ok += 1
            except Exception as e:
                flash(f'Ошибка {f.filename}: {e}', 'danger')
            finally:
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
        if ok: flash(f'Загружено: {ok} файл(ов)', 'success')
        return redirect(url_for('index'))
    return render_template('upload.html')

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if request.method == 'POST':
        new_uri = request.form.get('mongo_uri','').strip() or 'mongodb://localhost:27017'
        new_db  = request.form.get('db_name','').strip() or 'buhotch'
        if not os.environ.get('MONGO_URI'):
            _save_conf({'mongo_uri': new_uri, 'db_name': new_db})
        new_backend = storage.switch_backend(new_uri, new_db)
        if new_backend == 'mongo':
            flash(f'MongoDB подключена: {new_uri}', 'success')
        else:
            flash(f'MongoDB недоступна ({new_uri}) — используется SQLite', 'warning')
        return redirect(url_for('settings'))
    return render_template('settings.html', db_ok=(storage.get_backend()=='mongo'))

@app.route('/api/report/<path:report_id>')
def api_report(report_id):
    doc = storage.find_one(report_id)
    if doc is None:
        return jsonify({'error': 'not found'}), 404
    try:
        return app.response_class(
            json_util.dumps(doc, ensure_ascii=False, indent=2),
            mimetype='application/json')
    except Exception:
        return jsonify(doc)
@app.route('/api/reports')
def api_list():
    q = request.args.get('q', '').strip()
    try:
        docs = storage.find_many(q)
        rows = []
        for r in docs:
            d = r.get('dokument', {})
            rows.append({
                'id':       r['_id'],
                'org':      _org_name(r),
                'inn':      _inn(r),
                'kpp':      str(d.get('sv_np',{}).get('npyul',{}).get('kpp','—')),
                'god':      str(d.get('otchetgod','—')),
                'period':   _fmt_period(d.get('period','')),
                'data_dok': d.get('datadok','—'),
                'knd':      str(d.get('knd','—')),
                'korr':     d.get('nomkorr', 0),
            })
        return jsonify({'ok': True, 'data': rows})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@app.route('/api/reports/<path:report_id>')
def api_detail(report_id):
    try:
        doc = storage.find_one(report_id)
        if doc is None:
            return jsonify({'ok': False, 'error': 'not found'}), 404
        d = doc.get('dokument', {})
        sections = []
        for _, tl_key, title in REPORT_SECTIONS:
            sec = d.get(tl_key)
            if sec is not None:
                sections.append({
                    'key':   tl_key,
                    'title': title,
                    'rows':  [list(r) for r in flatten_for_display(sec)],
                })
        return jsonify({'ok': True, 'data': {
            'id_faila':  doc.get('id_faila',''),
            'org':       _org_name(doc),
            'inn':       _inn(doc),
            'kpp':       str(d.get('sv_np',{}).get('npyul',{}).get('kpp','—')),
            'god':       str(d.get('otchetgod','—')),
            'period':    _fmt_period(d.get('period','')),
            'data_dok':  d.get('datadok','—'),
            'knd':       str(d.get('knd','—')),
            'korr':      d.get('nomkorr', 0),
            'vers_prog': doc.get('vers_prog',''),
            'vers_form': doc.get('vers_form',''),
            'sections':  sections,
        }})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@app.route('/api/status')
def api_status():
    return jsonify({
        'backend':   storage.get_backend(),
        'mongo_uri': get_mongo_uri(),
        'db_name':   get_db_name(),
    })


@app.route('/api/settings', methods=['POST'])
def api_settings_post():
    body    = request.get_json() or {}
    new_uri = (body.get('mongo_uri') or '').strip() or 'mongodb://localhost:27017'
    new_db  = (body.get('db_name')  or '').strip() or 'buhotch'
    if not os.environ.get('MONGO_URI'):
        _save_conf({'mongo_uri': new_uri, 'db_name': new_db})
    new_backend = storage.switch_backend(new_uri, new_db)
    return jsonify({'ok': True, 'backend': new_backend})


@app.route('/api/upload', methods=['POST'])
def api_upload_post():
    import traceback
    results = []
    for f in request.files.getlist('xml_files'):
        if not f.filename: continue
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.xml') as tmp:
                tmp_path = tmp.name
                f.save(tmp_path)
            # файл закрыт — теперь парсим
            doc = parse_file(tmp_path)
            storage.upsert(doc)
            results.append({'name': f.filename, 'ok': True, 'id': doc['_id']})
        except Exception as e:
            traceback.print_exc()
            results.append({'name': f.filename, 'ok': False, 'error': str(e)})
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
    return jsonify({'ok': True, 'results': results})

@app.errorhandler(Exception)
def handle_error(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return jsonify({'ok': False, 'error': e.description}), e.code
    if request.path.startswith('/api/'):
        import traceback
        return jsonify({'ok': False, 'error': str(e), 'trace': traceback.format_exc()}), 500
    raise e

if __name__ == '__main__':
    print(f'Backend: {storage.get_backend()}  |  http://localhost:5000')
    app.run(debug=True, host='0.0.0.0', port=5000)
"""
parser.py — parse NO_BUHOTCH XML → MongoDB document.

Usage:
    python parser.py <path_to_xml> [--mongo mongodb://localhost:27017]
"""

import sys
import json
import argparse
from xml.etree import ElementTree as ET
from schema import translit, REPORT_SECTIONS, RU_TO_TRANSLIT


def _detect_encoding(path: str) -> str:
    with open(path, 'rb') as f:
        header = f.read(200).decode('ascii', errors='replace')
    if 'windows-1251' in header.lower() or 'cp1251' in header.lower():
        return 'windows-1251'
    if 'utf-8' in header.lower():
        return 'utf-8'
    return 'windows-1251'


def element_to_dict(el) -> dict:
    """Recursively convert XML element to dict with transliterated keys."""
    result = {}

    # attributes
    for attr_name, attr_val in el.attrib.items():
        key = translit(attr_name)
        # try numeric coercion
        try:
            result[key] = int(attr_val)
        except (ValueError, TypeError):
            try:
                result[key] = float(attr_val)
            except (ValueError, TypeError):
                result[key] = attr_val

    # child elements
    children_by_tag = {}
    for child in el:
        tag = child.tag  # no namespace expected
        tkey = translit(tag)
        child_dict = element_to_dict(child)

        if tkey in children_by_tag:
            # already seen → make list
            existing = result.get(tkey)
            if isinstance(existing, list):
                existing.append(child_dict)
            else:
                result[tkey] = [existing, child_dict]
        else:
            children_by_tag[tkey] = True
            result[tkey] = child_dict

    # element text
    if el.text and el.text.strip():
        if result:
            result['_text'] = el.text.strip()
        else:
            result = el.text.strip()

    return result


def parse_file(path: str) -> dict:
    """Parse XML file, return MongoDB-ready document."""
    enc = _detect_encoding(path)
    with open(path, 'rb') as f:
        raw = f.read().decode(enc)

    # Normalize encoding declaration
    raw = raw.replace(f'encoding="{enc.upper()}"', 'encoding="utf-8"')
    raw = raw.replace(f'encoding="{enc.lower()}"', 'encoding="utf-8"')
    raw = raw.replace('encoding="WINDOWS-1251"', 'encoding="utf-8"')

    root = ET.fromstring(raw.encode('utf-8'))

    # Top-level <Файл> attributes
    id_faila = root.get('ИдФайл') or root.get('IdFaila', '')
    vers_prog = root.get('ВерсПрог', '')
    vers_form = root.get('ВерсФорм', '')

    doc_el = root.find('Документ')
    if doc_el is None:
        raise ValueError('Element <Документ> not found')

    # Документ attributes
    dokument = {}
    for attr_name, attr_val in doc_el.attrib.items():
        key = translit(attr_name)
        try:
            dokument[key] = int(attr_val)
        except (ValueError, TypeError):
            dokument[key] = attr_val

    # Parse each known section
    for ru_name, tl_key, _ in REPORT_SECTIONS:
        sec_el = doc_el.find(ru_name)
        if sec_el is not None:
            dokument[tl_key] = element_to_dict(sec_el)

    # Also parse unknown children not in REPORT_SECTIONS
    known_ru = {ru for ru, _, _ in REPORT_SECTIONS}
    for child in doc_el:
        if child.tag not in known_ru:
            tkey = translit(child.tag)
            if tkey not in dokument:
                dokument[tkey] = element_to_dict(child)

    return {
        '_id': id_faila,
        'id_faila': id_faila,
        'vers_prog': vers_prog,
        'vers_form': vers_form,
        'dokument': dokument,
    }


def save_to_mongo(doc: dict, mongo_uri: str, db_name: str = 'buhotch', collection: str = 'reports'):
    from pymongo import MongoClient
    from pymongo.errors import DuplicateKeyError

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    col = client[db_name][collection]
    try:
        col.replace_one({'_id': doc['_id']}, doc, upsert=True)
        print(f'[OK] Saved: {doc["_id"]}')
    except Exception as e:
        print(f'[ERR] {e}')
    finally:
        client.close()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Parse NO_BUHOTCH XML → MongoDB')
    ap.add_argument('xml', nargs='+', help='XML file(s)')
    ap.add_argument('--mongo', default='mongodb://localhost:27017', help='MongoDB URI')
    ap.add_argument('--dry-run', action='store_true', help='Print JSON, no DB write')
    args = ap.parse_args()

    for path in args.xml:
        print(f'Parsing: {path}')
        try:
            doc = parse_file(path)
            if args.dry_run:
                print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
            else:
                save_to_mongo(doc, args.mongo)
        except Exception as e:
            print(f'[ERR] {path}: {e}')

"""Writes a Superset frontend language pack (`messages.json`, Jed 1.x) from
its `messages.po`, at image build (image/Dockerfile).

The upstream image ships the `.po` files only; Superset's frontend build
makes the packs with the `po2json` npm tool (`--format jed1.x`), which the
image has no Node.js to run. This is the same transformation with Babel,
which the image has: one entry per translated message, keyed by its id
(`context` + U+0004 + id when it has a context), its value the list of
forms. Untranslated and fuzzy messages, and those Babel's checks reject
(placeholders that do not match the id's), are left out, as `pybabel
compile` leaves them out of the backend's `.mo`, so both speak the same
strings; Superset's frontend shows the English text for a missing key.

    python po2json.py <messages.po> <messages.json> <locale>
"""

import json
import sys

from babel.messages.pofile import read_po


def pack(po_path, locale):
    with open(po_path, "rb") as f:
        catalog = read_po(f, locale=locale)
    header = {
        "domain": "superset",
        "plural_forms": catalog.plural_forms,
        "lang": locale,
    }
    data = {"": header}
    rejected = {id(message) for message, _errors in catalog.check()}
    for message in catalog:
        if not message.id or message.fuzzy or id(message) in rejected:
            continue
        ids = message.id if isinstance(message.id, (list, tuple)) else (message.id,)
        forms = message.string if isinstance(message.string, (list, tuple)) else (message.string,)
        if not all(forms):
            continue
        key = ids[0] if message.context is None else f"{message.context}\x04{ids[0]}"
        data[key] = list(forms)
    return {"domain": "superset", "locale_data": {"superset": data}}


def main():
    po_path, json_path, locale = sys.argv[1:4]
    result = pack(po_path, locale)
    with open(json_path, "w", encoding="utf8") as f:
        json.dump(result, f, ensure_ascii=False, sort_keys=True)
    count = len(result["locale_data"]["superset"]) - 1
    print(f"{json_path}: {count} messages")
    if count == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()

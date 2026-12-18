"""Як репліка зливає свою версію з чужою. Крок 4 — ваш.

Версія — це dict:
    {"znach": <значення>, "ts": <час запису за годинником репліки>, "vuzol": "R1"}
Для журналу замірів `znach` — список записів {"id": "a1b2c3", "tekst": "...", "vuzol": "R1"}.

Перевірка: `python perevirka_zlyttia.py`.
"""


def obyednaty(mia, chuzha):
    """злиття множин за id (записи не губляться); не-списки: останній виграє

    mia — версія цієї репліки (або None, якщо ключа ще немає), chuzha — версія сусіда.
    Повертає версію, яка лишиться на репліці.
    """
    if mia is None:
        return chuzha
    if chuzha is None:
        return mia
    peremozhets = max(mia, chuzha, key=lambda v: (v["ts"], v["vuzol"]))
    if isinstance(mia["znach"], list) and isinstance(chuzha["znach"], list):
        za_id = {}
        for zapys in mia["znach"] + chuzha["znach"]:
            za_id.setdefault(zapys["id"], zapys)
        spysok = sorted(za_id.values(), key=lambda e: e["id"])
        return {"znach": spysok, "ts": peremozhets["ts"], "vuzol": peremozhets["vuzol"]}
    return peremozhets

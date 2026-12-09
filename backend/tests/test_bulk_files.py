"""Edició massiva: afegir una fila al final d'una taula (p.ex. el níquel)."""
from app.routes.bulk import _afegir_files, _validar_files

NIQUEL = {'taula': 'metalls_pesants', 'parametre': 'Níquel / Níquel', 'valor': '≤ 0,5 mg/kg'}


def test_afegeix_al_final_sense_tocar_les_altres():
    original = [{'parametre': 'Cadmio / Cadmi', 'valor': '≤ 0,05 mg/kg'}]
    contingut = {'metalls_pesants': original}
    assert _afegir_files(contingut, [NIQUEL], 'crear') == [NIQUEL]
    assert contingut['metalls_pesants'][0] == original[0]
    assert contingut['metalls_pesants'][1] == {'parametre': 'Níquel / Níquel', 'valor': '≤ 0,5 mg/kg'}
    # La llista de la versió anterior no es modifica (versions immutables)
    assert len(original) == 1


def test_no_duplica_si_ja_hi_es():
    contingut = {'metalls_pesants': [{'parametre': '<b>níquel</b>', 'valor': 'x'}]}
    assert _afegir_files(contingut, [NIQUEL], 'crear') == []
    assert len(contingut['metalls_pesants']) == 1


def test_taula_inexistent_segons_mode():
    contingut = {}
    assert _afegir_files(contingut, [NIQUEL], 'saltar') == []
    assert 'metalls_pesants' not in contingut
    assert _afegir_files(contingut, [NIQUEL], 'crear') == [NIQUEL]
    assert len(contingut['metalls_pesants']) == 1


def test_validacio():
    assert _validar_files([NIQUEL])[1] is None
    assert _validar_files([{'taula': 'pesticidas', 'parametre': 'x'}])[1]
    assert _validar_files([{'taula': 'metalls_pesants', 'parametre': ' '}])[1]

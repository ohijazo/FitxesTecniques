"""Tests de cli_notes_taules.py (notes grises dins de les taules)."""
from app.cli_notes_taules import _nota_es, _separar_antic

SPAN = '<span style="font-size: 0.75em; color: #595959; font-style: italic;">'
ORIG = f'Índice de caída / Índex de caiguda<br>{SPAN}Según RD 677/2016 / Segons RD 677/2016</span>'


def test_separacio_antiga_reprodueix_l_error():
    assert _separar_antic(ORIG, 'es') == 'Índice de caída'
    assert _separar_antic(ORIG, 'ca').startswith('Índex de caiguda<br>')


def test_nota_es():
    assert _nota_es(ORIG) == 'Según RD 677/2016'
    assert _nota_es('Humedad / Humitat') == ''

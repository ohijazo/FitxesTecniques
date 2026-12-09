"""Una marca en línia oberta dins d'un camp no pot passar al camp següent del PDF."""
from app.services.pdf_generator import _tancar_marques


def test_tanca_cursiva_oberta():
    assert _tancar_marques('text <em>nota') == 'text <em>nota</em>'


def test_treu_tancament_orfe():
    assert _tancar_marques('text</em> més') == 'text més'


def test_mal_niuat():
    assert _tancar_marques('<em><span>a</em>b</span>') == '<em><span>a</span></em>b'


def test_html_correcte_no_es_toca():
    html = '<p>a <strong>b</strong></p><br><span style="color: #595959;"><em>c</em></span>'
    assert _tancar_marques(html) == html


def test_taula_de_llista_no_es_toca():
    html = '<table class="list-table"><tr><td>-</td><td><i>x</i></td></tr></table>'
    assert _tancar_marques(html) == html

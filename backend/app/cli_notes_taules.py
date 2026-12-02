"""Correcció de les notes grises dins de les taules a les traduccions ca/es.

Fins ara, el paràmetre bilingüe
    'Índice de caída / Índex de caiguda<br><span …>Según RD 677/2016 / Segons RD 677/2016</span>'
es tallava pel primer ' / ': en castellà es perdia la nota i en català sortia
en els dos idiomes. Aquesta ordre torna a separar aquests paràmetres a les
traduccions 'ca' i 'es' de la VERSIÓ ACTIVA.

    flask corregir-notes-taules [--aplicar] [--copia FITXER]

Per defecte és una SIMULACIÓ. Només es canvia una fila si el valor desat és
exactament el que donava la separació antiga (no es trepitgen correccions
manuals). L'estat de la traducció es manté i queda una entrada a l'historial.
A en/pt/it s'afegeix la nota «Según RD 677/2016» traduïda amb un text fix;
les altres files sense nota es llisten per revisar-les a mà.
"""
import json
import re
from datetime import datetime, timezone

import click
from sqlalchemy.orm.attributes import flag_modified

from app.services.pdf_generator import _starts_with_secondary_prefix
from app.services.word_parser import SECONDARY_STYLE

USUARI_CORRECCIO = 'correcció de notes de taula'


def _separar_antic(text, idioma):
    """La separació d'abans (amb l'error), per reconèixer què no s'ha tocat a mà."""
    if not text or not isinstance(text, str) or ' / ' not in text:
        return text
    parts = text.split(' / ', 1)
    return parts[0 if idioma == 'es' else 1].strip()


def _te_nota(parametre):
    """Nota gris sota el paràmetre: marcada pel parser Word (#595959) o, a les
    fitxes fetes a la plataforma, una línia que comença per «Según / Segons…»
    (la mateixa regla que pinta la nota de gris al PDF)."""
    if not isinstance(parametre, str):
        return False
    if '#595959' in parametre:
        return True
    from app.services.traduccio import _a_text_pla
    linies = [l for l in _a_text_pla(parametre).split('\n') if l.strip()]
    return any(_starts_with_secondary_prefix(l) for l in linies[1:])


# Nota «Según RD 677/2016» a en/pt/it (decisió de l'usuari: text fix, estat es manté)
_NOTES_FIXES = {
    'en': 'According to RD 677/2016',
    'pt': 'Segundo o RD 677/2016',
    'it': 'Secondo il RD 677/2016',
}


def _nota_es(parametre):
    """Text de la nota gris (en castellà) d'un paràmetre original, sense marques."""
    from app.services.traduccio import _separar_parametre
    linies = (_separar_parametre(parametre, 'es') or '').split('<br>')
    return re.sub(r'<[^>]+>', '', linies[-1]).strip() if len(linies) > 1 else ''


_SPAN_GRIS_RE = re.compile(r'(<span[^>]*#595959[^>]*>)(.*?)(</span>)', re.DOTALL)


def _netejar(text):
    return re.sub(r'<[^>]+>', '', text or '').replace('&nbsp;', ' ').strip()


def _corregir_nota_bilingue(desat, orig, idioma):
    """Fila retocada a mà on la nota gris encara és bilingüe ('Según … / Segons …').

    Només es canvia el text de dins del span si coincideix exactament amb una
    línia de nota de l'original; la resta del que hi ha desat no es toca.
    Retorna el nou valor o None si no hi ha res a fer.
    """
    if not isinstance(desat, str):
        return None
    from app.services.traduccio import _a_text_pla
    notes = {_netejar(l) for l in _a_text_pla(orig).split('\n')[1:]}
    notes = {n for n in notes if ' / ' in n}

    def substituir(m):
        interior = _netejar(m.group(2))
        if interior not in notes:
            return m.group(0)
        part = interior.split(' / ', 1)[0 if idioma == 'es' else 1].strip()
        return f'{m.group(1)}{part}{m.group(3)}'

    nou = _SPAN_GRIS_RE.sub(substituir, desat)
    return nou if nou != desat else None


def registrar(app):
    @app.cli.command('corregir-notes-taules')
    @click.option('--aplicar', is_flag=True, help='Desa els canvis. Sense això, només simula.')
    @click.option('--copia', default=None, help='Fitxer JSON de còpia de seguretat (per defecte a /tmp).')
    @click.option('--art-codi', default=None, help='Només aquesta fitxa, amb el detall de cada fila.')
    def corregir_notes_taules(aplicar, copia, art_codi):
        """Separa bé les notes grises dels paràmetres de taula a les traduccions ca/es."""
        from app import db
        from app.models import FitxaTecnica, VersioFitxa, TraduccioVersio
        from app.routes.traduccions import _invalidar_pdf
        from app.services.traduccio import CAMPS_TAULA, _separar_parametre

        ara = datetime.now(timezone.utc)
        copia = copia or f"/tmp/notes_taules_copia_{ara:%Y%m%d_%H%M%S}.json"
        registre, revisar = [], []
        n_trad = n_files = 0

        fitxes = FitxaTecnica.query.order_by(FitxaTecnica.art_codi)
        if art_codi:
            fitxes = fitxes.filter_by(art_codi=art_codi)
        for f in fitxes:
            v = VersioFitxa.query.filter_by(fitxa_id=f.id, activa=True).first()
            if not v or not v.contingut:
                continue
            for t in TraduccioVersio.query.filter_by(versio_id=v.id):
                nou = json.loads(json.dumps(t.contingut or {}))
                canvis = []
                for camp in CAMPS_TAULA:
                    originals = v.contingut.get(camp) or []
                    for i, fila in enumerate(nou.get(camp) or []):
                        if not isinstance(fila, dict) or i >= len(originals):
                            continue
                        orig = (originals[i] or {}).get('parametre')
                        if not _te_nota(orig):
                            continue
                        desat = fila.get('parametre')
                        if art_codi:
                            click.echo(f'{camp} fila {i + 1} [{t.idioma}, {t.estat}]\n'
                                       f'  original: {orig!r}\n  desat:    {desat!r}')
                        if t.idioma in ('ca', 'es'):
                            bo = _separar_parametre(orig, t.idioma)
                            if desat == _separar_antic(orig, t.idioma) and desat != bo:
                                canvis.append({'camp': camp, 'fila': i, 'abans': desat, 'despres': bo})
                                fila['parametre'] = bo
                            elif (bo := _corregir_nota_bilingue(desat, orig, t.idioma)):
                                canvis.append({'camp': camp, 'fila': i, 'abans': desat, 'despres': bo})
                                fila['parametre'] = bo
                        elif not _te_nota(desat):
                            nota = _NOTES_FIXES.get(t.idioma)
                            if desat and nota and _nota_es(orig) == 'Según RD 677/2016':
                                bo = f'{desat}<br><span style="{SECONDARY_STYLE}">{nota}</span>'
                                canvis.append({'camp': camp, 'fila': i, 'abans': desat, 'despres': bo})
                                fila['parametre'] = bo
                            else:
                                revisar.append(f'{f.art_codi} v{v.num_versio} {t.idioma} {camp} fila {i + 1}: {desat!r}')
                if not canvis:
                    continue
                n_trad += 1
                n_files += len(canvis)
                registre.append({'art_codi': f.art_codi, 'versio_id': v.id, 'idioma': t.idioma,
                                 'estat': t.estat, 'canvis': canvis})
                if aplicar:
                    t.contingut = nou
                    flag_modified(t, 'contingut')
                    t.updated_at = ara
                    t.updated_by = USUARI_CORRECCIO
                    t.desar_historial('correccio', USUARI_CORRECCIO)   # l'estat es manté
                    _invalidar_pdf(f, v, t.idioma)

        click.echo(f'Traduccions a corregir: {n_trad} ({n_files} files)')
        for e in registre[:5]:
            c = e['canvis'][0]
            click.echo(f"  {e['art_codi']} {e['idioma']} {c['camp']}: {c['abans']!r}\n      -> {c['despres']!r}")
        if revisar:
            click.echo(f'\nFiles en/pt/it sense la nota (revisar a mà a l\'editor): {len(revisar)}')
            for r in revisar:
                click.echo(f'  {r}')
        if aplicar:
            with open(copia, 'w', encoding='utf-8') as fh:
                json.dump({'data': ara.isoformat(), 'traduccions': registre}, fh, ensure_ascii=False, indent=1)
            db.session.commit()
            click.echo(f'\nDESAT. Còpia: {copia}')
        else:
            db.session.rollback()
            click.echo("\nSIMULACIÓ: no s'ha desat res. Torna-ho a executar amb --aplicar per desar.")

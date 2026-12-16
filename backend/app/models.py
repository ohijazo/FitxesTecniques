from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


class Usuari(db.Model):
    __tablename__ = 'usuari'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(200), unique=True, nullable=False)
    nom = db.Column(db.String(200), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    rol = db.Column(db.String(20), nullable=False, default='visualitzador')
    actiu = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'nom': self.nom,
            'rol': self.rol,
            'actiu': self.actiu,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class DestiDistribucio(db.Model):
    __tablename__ = 'desti_distribucio'

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    tipus = db.Column(db.String(20), nullable=False)  # 'ftp' | 'xarxa' | 'sap' | 'sharepoint'
    configuracio = db.Column(db.JSON, nullable=False, default={})
    patro_nom_fitxer = db.Column(db.String(200), nullable=False, default='{art_codi}.pdf')
    actiu = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    created_by = db.Column(db.String(100))

    def to_dict(self, include_config=False):
        data = {
            'id': self.id,
            'nom': self.nom,
            'tipus': self.tipus,
            'patro_nom_fitxer': self.patro_nom_fitxer,
            'actiu': self.actiu,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'created_by': self.created_by,
        }
        if include_config:
            # No exposar secrets al frontend
            config = dict(self.configuracio) if self.configuracio else {}
            for sensitive_key in ('password', 'client_secret'):
                if config.get(sensitive_key):
                    config[sensitive_key] = '********'
            data['configuracio'] = config
        return data


class TipusFitxa(db.Model):
    __tablename__ = 'tipus_fitxa'

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    descripcio = db.Column(db.Text, default='')
    actiu = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    seccions = db.relationship('SeccioFitxa', backref='tipus',
                               lazy='dynamic', order_by='SeccioFitxa.ordre',
                               cascade='all, delete-orphan')

    def to_dict(self, include_seccions=False):
        data = {
            'id': self.id,
            'nom': self.nom,
            'slug': self.slug,
            'descripcio': self.descripcio,
            'actiu': self.actiu,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'num_seccions': self.seccions.count(),
        }
        if include_seccions:
            data['seccions'] = [s.to_dict(include_camps=True) for s in self.seccions]
        return data


class FitxaTecnica(db.Model):
    __tablename__ = 'fitxa_tecnica'

    id = db.Column(db.Integer, primary_key=True)
    tipus_id = db.Column(db.Integer, db.ForeignKey('tipus_fitxa.id'), nullable=True)
    art_codi = db.Column(db.String(50), unique=True, nullable=False)
    nom_producte = db.Column(db.String(200), nullable=False)
    categoria = db.Column(db.String(100))
    estat = db.Column(db.String(20), default='esborrany')
    tipus_producte = db.Column(db.String(20), nullable=False, default='elaborat')
    es_client = db.Column(db.Boolean, default=False)
    observacions = db.Column(db.Text, default='')
    # Idiomes en què ha d'estar disponible la fitxa (a més del PDF principal):
    # llista de codis 'ca' | 'es' | 'en' | 'pt'. Ho marca Qualitat.
    idiomes = db.Column(db.JSON, nullable=False, default=list, server_default='[]')
    # Fitxa elaborada per a un client (p.ex. 60360-MC): apunta a la fitxa
    # comercialitzada del mateix producte (60360). Al PDF s'imprimeix el codi
    # de la base i no es distribueix als destins (s'envia per correu).
    fitxa_base_id = db.Column(db.Integer, db.ForeignKey('fitxa_tecnica.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))
    created_by = db.Column(db.String(100))

    tipus_rel = db.relationship('TipusFitxa', backref='fitxes')
    versions = db.relationship('VersioFitxa', backref='fitxa',
                               lazy='dynamic', order_by='VersioFitxa.num_versio.desc()')
    fitxa_base = db.relationship('FitxaTecnica', remote_side=[id],
                                 backref=db.backref('variants_client', lazy='dynamic'))

    @property
    def codi_pdf(self):
        """Codi que s'imprimeix al PDF i als noms dels adjunts."""
        return self.fitxa_base.art_codi if self.fitxa_base else self.art_codi

    def to_dict(self, include_versions=False):
        data = {
            'id': self.id,
            'tipus_id': self.tipus_id,
            'tipus_nom': self.tipus_rel.nom if self.tipus_rel else None,
            'art_codi': self.art_codi,
            'nom_producte': self.nom_producte,
            'categoria': self.categoria,
            'estat': self.estat,
            'tipus_producte': self.tipus_producte or 'elaborat',
            'es_client': self.es_client,
            'observacions': self.observacions or '',
            'idiomes': self.idiomes or [],
            'fitxa_base_id': self.fitxa_base_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'created_by': self.created_by,
        }
        if include_versions:
            data['versions'] = [v.to_dict() for v in self.versions]
            base = self.fitxa_base
            data['fitxa_base'] = ({'id': base.id, 'art_codi': base.art_codi,
                                   'nom_producte': base.nom_producte} if base else None)
            data['variants_client'] = [{'id': v.id, 'art_codi': v.art_codi}
                                       for v in self.variants_client]
        return data


class VersioFitxa(db.Model):
    __tablename__ = 'versio_fitxa'

    id = db.Column(db.Integer, primary_key=True)
    fitxa_id = db.Column(db.Integer, db.ForeignKey('fitxa_tecnica.id'), nullable=False)
    num_versio = db.Column(db.Integer, nullable=False)
    descripcio_canvi = db.Column(db.Text, nullable=False)
    contingut = db.Column(db.JSON)
    fitxer_docx = db.Column(db.String(500))
    fitxer_pdf = db.Column(db.String(500))
    data_revisio = db.Column(db.DateTime, nullable=True)
    data_comprovacio = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    created_by = db.Column(db.String(100))
    activa = db.Column(db.Boolean, default=False)
    estat_versio = db.Column(db.String(20), default='esborrany')  # esborrany|en_revisio|aprovada|publicada
    aprovat_per = db.Column(db.String(100))
    aprovat_at = db.Column(db.DateTime, nullable=True)

    distribucions = db.relationship('Distribucio', backref='versio', lazy='dynamic')

    def _resolve_nom(self, email):
        """Retorna el nom de l'usuari a partir de l'email, o l'email si no el troba."""
        if not email:
            return None
        u = Usuari.query.filter_by(email=email).first()
        return u.nom if u else email

    def to_dict(self):
        return {
            'id': self.id,
            'fitxa_id': self.fitxa_id,
            'num_versio': self.num_versio,
            'descripcio_canvi': self.descripcio_canvi,
            'contingut': self.contingut,
            'fitxer_docx': self.fitxer_docx,
            'fitxer_pdf': self.fitxer_pdf,
            'data_revisio': self.data_revisio.isoformat() if self.data_revisio else None,
            'data_comprovacio': self.data_comprovacio.isoformat() if self.data_comprovacio else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'created_by': self._resolve_nom(self.created_by),
            'activa': self.activa,
            'estat_versio': self.estat_versio or 'esborrany',
            'aprovat_per': self._resolve_nom(self.aprovat_per),
            'aprovat_at': self.aprovat_at.isoformat() if self.aprovat_at else None,
        }


class TraduccioVersio(db.Model):
    """Traducció d'una versió de fitxa a un idioma.

    És una capa a part: no modifica mai versio_fitxa.contingut (les versions
    són immutables). Corregir una traducció no crea una revisió nova.
    """
    __tablename__ = 'traduccio_versio'
    __table_args__ = (db.UniqueConstraint('versio_id', 'idioma', name='uq_traduccio_versio_idioma'),)

    id = db.Column(db.Integer, primary_key=True)
    # ON DELETE CASCADE: els esborrats de versions/fitxes existents no s'han de tocar
    versio_id = db.Column(db.Integer, db.ForeignKey('versio_fitxa.id', ondelete='CASCADE'),
                          nullable=False, index=True)
    idioma = db.Column(db.String(5), nullable=False)          # ca | es | en | pt
    contingut = db.Column(db.JSON, nullable=False, default=dict)  # només camps traduïbles
    estat = db.Column(db.String(20), nullable=False, default='pendent')  # pendent | revisada
    origen = db.Column(db.String(20))                          # separat | ia | manual | copiada
    camps_canviats = db.Column(db.JSON)                        # camps a revisar (text font canviat)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    created_by = db.Column(db.String(100))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_by = db.Column(db.String(100))
    revisat_at = db.Column(db.DateTime, nullable=True)
    revisat_by = db.Column(db.String(100))

    def to_dict(self, include_contingut=True):
        data = {
            'id': self.id,
            'versio_id': self.versio_id,
            'idioma': self.idioma,
            'estat': self.estat,
            'origen': self.origen,
            'camps_canviats': self.camps_canviats or [],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'created_by': self.created_by,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'updated_by': self.updated_by,
            'revisat_at': self.revisat_at.isoformat() if self.revisat_at else None,
            'revisat_by': self.revisat_by,
        }
        if include_contingut:
            data['contingut'] = self.contingut or {}
        return data

    def desar_historial(self, accio, usuari):
        """Afegeix a l'historial una còpia de l'estat actual (cal flush/commit després)."""
        import copy
        h = TraduccioHistorial(
            traduccio_id=self.id, versio_id=self.versio_id, idioma=self.idioma,
            contingut=copy.deepcopy(self.contingut or {}), estat=self.estat,
            origen=self.origen, accio=accio,
            camps_canviats=list(self.camps_canviats or []),
            created_by=usuari,
        )
        db.session.add(h)
        return h

    def ultima_copia(self, usuari=None):
        """Còpia de l'historial que correspon a l'estat actual de la traducció.

        Les traduccions desades abans que existís l'historial no en tenen cap:
        se'n crea una ('inicial') perquè el que s'envia quedi sempre registrat.
        """
        h = TraduccioHistorial.query.filter_by(traduccio_id=self.id)\
            .order_by(TraduccioHistorial.id.desc()).first()
        if h and h.estat == self.estat and h.contingut == (self.contingut or {}):
            return h
        h = self.desar_historial('inicial', usuari)
        db.session.flush()
        return h


class TraduccioHistorial(db.Model):
    """Còpia completa d'una traducció cada vegada que es desa, es revisa o
    s'actualitza automàticament. Només s'hi afegeixen registres (audit trail):
    mai no s'editen ni s'esborren des de l'aplicació."""
    __tablename__ = 'traduccio_historial'

    id = db.Column(db.Integer, primary_key=True)
    # Sense FK a traduccio_versio/versio_fitxa: l'historial ha de sobreviure
    # encara que s'esborri la versió (mateix criteri que EnviamentEmailItem).
    traduccio_id = db.Column(db.Integer, nullable=False, index=True)
    versio_id = db.Column(db.Integer, nullable=False, index=True)
    idioma = db.Column(db.String(5), nullable=False)
    contingut = db.Column(db.JSON, nullable=False)
    estat = db.Column(db.String(20), nullable=False)       # pendent | revisada
    origen = db.Column(db.String(20))
    accio = db.Column(db.String(20), nullable=False)       # desada | revisada | automatica | inicial | importada | correccio
    camps_canviats = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    created_by = db.Column(db.String(100))

    def to_dict(self, include_contingut=False):
        data = {
            'id': self.id,
            'traduccio_id': self.traduccio_id,
            'versio_id': self.versio_id,
            'idioma': self.idioma,
            'estat': self.estat,
            'origen': self.origen,
            'accio': self.accio,
            'camps_canviats': self.camps_canviats or [],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'created_by': self.created_by,
        }
        if include_contingut:
            data['contingut'] = self.contingut or {}
        return data


class Distribucio(db.Model):
    __tablename__ = 'distribucio'

    id = db.Column(db.Integer, primary_key=True)
    versio_id = db.Column(db.Integer, db.ForeignKey('versio_fitxa.id'), nullable=False)
    desti_id = db.Column(db.Integer, db.ForeignKey('desti_distribucio.id'), nullable=True)
    desti = db.Column(db.String(200), nullable=False)
    estat = db.Column(db.String(20), default='pendent')
    intents = db.Column(db.Integer, default=0)
    missatge_error = db.Column(db.Text)
    executat_at = db.Column(db.DateTime)
    executat_by = db.Column(db.String(100))
    # Idioma del fitxer distribuït ('ca'|'es'|'en'|'pt'|'it'). NULL = PDF principal
    # ({art_codi}.pdf), que és el que hi ha a tot l'historial anterior.
    idioma = db.Column(db.String(5), nullable=True)
    # Còpia exacta de la traducció que es va enviar (només fitxers d'idioma)
    traduccio_historial_id = db.Column(db.Integer, nullable=True)

    def to_dict(self):
        # Obtenir num_versio de la relació
        num_versio = None
        if self.versio:
            num_versio = self.versio.num_versio
        return {
            'id': self.id,
            'versio_id': self.versio_id,
            'num_versio': num_versio,
            'desti_id': self.desti_id,
            'desti': self.desti,
            'idioma': self.idioma,
            'traduccio_historial_id': self.traduccio_historial_id,
            'estat': self.estat,
            'intents': self.intents,
            'missatge_error': self.missatge_error,
            'executat_at': self.executat_at.isoformat() if self.executat_at else None,
            'executat_by': self._resolve_nom(self.executat_by),
        }

    def _resolve_nom(self, email):
        if not email:
            return None
        u = Usuari.query.filter_by(email=email).first()
        return u.nom if u else email


class SeccioFitxa(db.Model):
    __tablename__ = 'seccio_fitxa'

    id = db.Column(db.Integer, primary_key=True)
    tipus_id = db.Column(db.Integer, db.ForeignKey('tipus_fitxa.id'), nullable=True)
    titol = db.Column(db.String(200), nullable=False)
    ordre = db.Column(db.Integer, default=0)

    camps = db.relationship('CampFitxa', backref='seccio',
                            lazy='dynamic', order_by='CampFitxa.ordre',
                            cascade='all, delete-orphan')

    def to_dict(self, include_camps=True):
        data = {
            'id': self.id,
            'tipus_id': self.tipus_id,
            'titol': self.titol,
            'ordre': self.ordre,
        }
        if include_camps:
            data['camps'] = [c.to_dict() for c in self.camps]
        return data


class CampFitxa(db.Model):
    __tablename__ = 'camp_fitxa'

    id = db.Column(db.Integer, primary_key=True)
    seccio_id = db.Column(db.Integer, db.ForeignKey('seccio_fitxa.id'), nullable=True)
    categoria = db.Column(db.String(100))
    nom = db.Column(db.String(100), nullable=False)
    label = db.Column(db.String(100), nullable=False)
    tipus = db.Column(db.String(20), default='text')  # text|textarea|number|date|select|taula
    obligatori = db.Column(db.Boolean, default=False)
    ordre = db.Column(db.Integer, default=0)
    opcions = db.Column(db.JSON)  # per select: llista opcions; per taula: columnes
    valor_defecte = db.Column(db.Text)

    def to_dict(self):
        return {
            'id': self.id,
            'seccio_id': self.seccio_id,
            'categoria': self.categoria,
            'nom': self.nom,
            'label': self.label,
            'tipus': self.tipus,
            'obligatori': self.obligatori,
            'ordre': self.ordre,
            'opcions': self.opcions,
            'valor_defecte': self.valor_defecte,
        }


class JobBulk(db.Model):
    """Job d'una operació massiva (distribució o edició). Audit trail: no s'esborra mai."""
    __tablename__ = 'job_bulk'

    id = db.Column(db.Integer, primary_key=True)
    tipus = db.Column(db.String(40), nullable=False)  # 'distribucio_massiva' | ...
    estat = db.Column(db.String(20), nullable=False, default='creat')
    # estats: creat | processant | acabat | interromput | error
    total_items = db.Column(db.Integer, default=0)
    items_ok = db.Column(db.Integer, default=0)
    items_error = db.Column(db.Integer, default=0)
    items_pendents = db.Column(db.Integer, default=0)
    params = db.Column(db.JSON)
    created_by = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)
    arxivat = db.Column(db.Boolean, default=False)

    items = db.relationship('JobItem', backref='job',
                            lazy='dynamic', cascade='all, delete-orphan')

    def _resolve_nom(self, email):
        if not email:
            return None
        u = Usuari.query.filter_by(email=email).first()
        return u.nom if u else email

    def to_dict(self, include_stats=True):
        data = {
            'id': self.id,
            'tipus': self.tipus,
            'estat': self.estat,
            'total_items': self.total_items or 0,
            'items_ok': self.items_ok or 0,
            'items_error': self.items_error or 0,
            'items_pendents': self.items_pendents or 0,
            'params': self.params,
            'created_by': self._resolve_nom(self.created_by),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'finished_at': self.finished_at.isoformat() if self.finished_at else None,
            'arxivat': self.arxivat or False,
        }
        return data


class JobItem(db.Model):
    """Item individual d'un JobBulk (una operació atòmica)."""
    __tablename__ = 'job_item'

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('job_bulk.id'), nullable=False, index=True)
    fitxa_id = db.Column(db.Integer, db.ForeignKey('fitxa_tecnica.id'), nullable=False)
    desti_id = db.Column(db.Integer, db.ForeignKey('desti_distribucio.id'), nullable=True)
    estat = db.Column(db.String(20), nullable=False, default='pendent')
    # estats: pendent | processant | ok | error | omes
    missatge_error = db.Column(db.Text)
    # Detall estructurat del resultat (avui: comprovacions de desti). NULL per
    # als items de distribucio, que no en generen.
    resultat = db.Column(db.JSON, nullable=True)
    executat_at = db.Column(db.DateTime, nullable=True)
    intent_count = db.Column(db.Integer, default=0)
    locked_at = db.Column(db.DateTime, nullable=True)

    fitxa = db.relationship('FitxaTecnica')
    desti = db.relationship('DestiDistribucio')

    __table_args__ = (
        db.Index('ix_job_item_job_estat', 'job_id', 'estat'),
        db.Index('ix_job_item_estat_locked', 'estat', 'locked_at'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'job_id': self.job_id,
            'fitxa_id': self.fitxa_id,
            'fitxa_codi': self.fitxa.art_codi if self.fitxa else None,
            'fitxa_nom': self.fitxa.nom_producte if self.fitxa else None,
            'desti_id': self.desti_id,
            'desti_nom': self.desti.nom if self.desti else None,
            'estat': self.estat,
            'missatge_error': self.missatge_error,
            'resultat': self.resultat,
            'executat_at': self.executat_at.isoformat() if self.executat_at else None,
            'intent_count': self.intent_count or 0,
        }


class EstatFitxa(db.Model):
    """Catàleg d'estats que pot tenir una fitxa.
    El camp `accio` defineix què passa quan una fitxa canvia a aquest estat:
    - 'cap': res especial
    - 'esborrar_destins': obre un modal de confirmació i esborra el PDF
      dels destins on s'havia distribuït.
    Els estats `protegit=True` són del sistema i no es poden eliminar
    ni canviar el codi (es pot canviar nom, color, accio, ordre).
    """
    __tablename__ = 'estat_fitxa'

    id = db.Column(db.Integer, primary_key=True)
    codi = db.Column(db.String(30), unique=True, nullable=False)
    nom = db.Column(db.String(100), nullable=False)
    color = db.Column(db.String(20), default='#e5e7eb')
    color_text = db.Column(db.String(20), default='#374151')
    accio = db.Column(db.String(40), default='cap')
    protegit = db.Column(db.Boolean, default=False)
    ordre = db.Column(db.Integer, default=100)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            'id': self.id,
            'codi': self.codi,
            'nom': self.nom,
            'color': self.color or '#e5e7eb',
            'color_text': self.color_text or '#374151',
            'accio': self.accio or 'cap',
            'protegit': bool(self.protegit),
            'ordre': self.ordre if self.ordre is not None else 100,
        }


class RegistreEliminacio(db.Model):
    """Registre d'audit per fitxes eliminades."""
    __tablename__ = 'registre_eliminacio'

    id = db.Column(db.Integer, primary_key=True)
    art_codi = db.Column(db.String(50), nullable=False)
    nom_producte = db.Column(db.String(200), nullable=False)
    num_versions = db.Column(db.Integer, default=0)
    ultima_versio = db.Column(db.Integer, default=0)
    motiu = db.Column(db.Text, nullable=False)
    esborrat_ftp = db.Column(db.Boolean, default=False)
    eliminat_per = db.Column(db.String(200), nullable=False)
    eliminat_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            'id': self.id,
            'art_codi': self.art_codi,
            'nom_producte': self.nom_producte,
            'num_versions': self.num_versions,
            'ultima_versio': self.ultima_versio,
            'motiu': self.motiu,
            'esborrat_ftp': self.esborrat_ftp,
            'eliminat_per': self.eliminat_per,
            'eliminat_at': self.eliminat_at.isoformat() if self.eliminat_at else None,
        }


class EnviamentEmail(db.Model):
    """Registre d'audit dels enviaments de fitxes per correu. Mai s'eliminen."""
    __tablename__ = 'enviament_email'

    id = db.Column(db.Integer, primary_key=True)
    remitent = db.Column(db.String(200), nullable=False)
    per_a = db.Column(db.Text, nullable=False)        # adreces separades per ', '
    cc = db.Column(db.Text)
    assumpte = db.Column(db.String(500), nullable=False)
    cos = db.Column(db.Text)
    estat = db.Column(db.String(20), nullable=False, default='pendent')  # pendent|ok|error
    missatge_error = db.Column(db.Text)
    created_by = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    executat_at = db.Column(db.DateTime, nullable=True)

    items = db.relationship('EnviamentEmailItem', backref='enviament',
                            lazy='select', order_by='EnviamentEmailItem.id')

    def to_dict(self, include_items=True):
        data = {
            'id': self.id,
            'remitent': self.remitent,
            'per_a': self.per_a,
            'cc': self.cc,
            'assumpte': self.assumpte,
            'cos': self.cos,
            'estat': self.estat,
            'missatge_error': self.missatge_error,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'executat_at': self.executat_at.isoformat() if self.executat_at else None,
        }
        if include_items:
            data['items'] = [i.to_dict() for i in self.items]
        return data


class EnviamentEmailItem(db.Model):
    """Fitxa i versio exacta adjuntada en un enviament per correu."""
    __tablename__ = 'enviament_email_item'

    id = db.Column(db.Integer, primary_key=True)
    enviament_id = db.Column(db.Integer, db.ForeignKey('enviament_email.id'), nullable=False, index=True)
    # Sense FK a fitxa/versio: el registre ha de sobreviure si la fitxa s'elimina.
    fitxa_id = db.Column(db.Integer, nullable=False, index=True)
    versio_id = db.Column(db.Integer, nullable=False)
    art_codi = db.Column(db.String(50), nullable=False)
    num_versio = db.Column(db.Integer, nullable=False)
    nom_fitxer = db.Column(db.String(200), nullable=False)
    idioma = db.Column(db.String(5), nullable=True)   # NULL = PDF principal
    traduccio_historial_id = db.Column(db.Integer, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'fitxa_id': self.fitxa_id,
            'versio_id': self.versio_id,
            'art_codi': self.art_codi,
            'num_versio': self.num_versio,
            'nom_fitxer': self.nom_fitxer,
            'idioma': self.idioma,
            'traduccio_historial_id': self.traduccio_historial_id,
        }

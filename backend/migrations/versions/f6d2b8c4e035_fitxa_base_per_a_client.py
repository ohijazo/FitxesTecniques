"""fitxa base per a fitxes elaborades per a client

Revision ID: f6d2b8c4e035
Revises: e5c1a7b3d924
Create Date: 2026-12-16 10:00:00.000000

Additiva: columna opcional fitxa_base_id a fitxa_tecnica. Enllaça una fitxa
elaborada per a un client (p.ex. 60360-MC) amb la fitxa comercialitzada del
mateix producte (60360). No modifica cap dada existent.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f6d2b8c4e035'
down_revision = 'e5c1a7b3d924'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('fitxa_tecnica', schema=None) as batch_op:
        batch_op.add_column(sa.Column('fitxa_base_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_fitxa_tecnica_fitxa_base', 'fitxa_tecnica',
                                    ['fitxa_base_id'], ['id'])


def downgrade():
    with op.batch_alter_table('fitxa_tecnica', schema=None) as batch_op:
        batch_op.drop_constraint('fk_fitxa_tecnica_fitxa_base', type_='foreignkey')
        batch_op.drop_column('fitxa_base_id')

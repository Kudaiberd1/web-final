"""add telegram notifications

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-17 12:10:47.697969
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('notifications',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_notifications_sent_at'), 'notifications', ['sent_at'], unique=False)
    op.create_index(op.f('ix_notifications_user_id'), 'notifications', ['user_id'], unique=False)
    op.add_column('participants', sa.Column('reminded_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('telegram_chat_id', sa.BigInteger(), nullable=True))
    op.add_column('users', sa.Column('telegram_link_code', sa.String(length=64), nullable=True))
    op.add_column('users', sa.Column('telegram_link_expires_at', sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint('users_telegram_link_code_key', 'users', ['telegram_link_code'])
    op.create_unique_constraint('users_telegram_chat_id_key', 'users', ['telegram_chat_id'])


def downgrade() -> None:
    op.drop_constraint('users_telegram_link_code_key', 'users', type_='unique')
    op.drop_constraint('users_telegram_chat_id_key', 'users', type_='unique')
    op.drop_column('users', 'telegram_link_expires_at')
    op.drop_column('users', 'telegram_link_code')
    op.drop_column('users', 'telegram_chat_id')
    op.drop_column('participants', 'reminded_at')
    op.drop_index(op.f('ix_notifications_user_id'), table_name='notifications')
    op.drop_index(op.f('ix_notifications_sent_at'), table_name='notifications')
    op.drop_table('notifications')

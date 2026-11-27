"""hiring: jobs + applications + official meetings (HGV2-19/20/21)

Revision ID: b7d9f1a3c5e8
Revises: a3c5e7f9b1d2  (current develop head; repoint to f5d7e9a1b3c6 when the migration token comes, after #284)
Create Date: 2026-11-27

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b7d9f1a3c5e8'
down_revision: Union[str, Sequence[str], None] = 'a3c5e7f9b1d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('hiring_jobs',
        sa.Column('id', sa.String(40), primary_key=True),
        sa.Column('poster_id', sa.String(40), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('org_id', sa.String(40), nullable=True),
        sa.Column('title', sa.String(120), nullable=False), sa.Column('category', sa.String(40), nullable=False),
        sa.Column('description', sa.Text(), nullable=False), sa.Column('skills', sa.JSON(), nullable=False),
        sa.Column('salary_min', sa.BigInteger(), nullable=True), sa.Column('salary_max', sa.BigInteger(), nullable=True),
        sa.Column('exp_min', sa.Integer(), nullable=False), sa.Column('exp_max', sa.Integer(), nullable=True),
        sa.Column('vacancies', sa.Integer(), nullable=False), sa.Column('work_mode', sa.String(10), nullable=False),
        sa.Column('job_type', sa.String(12), nullable=False, server_default='full_time'),
        sa.Column('duration_months', sa.Integer(), nullable=True),
        sa.Column('location', sa.String(120), nullable=False), sa.Column('state', sa.String(40), nullable=False),
        sa.Column('deadline_at', sa.BigInteger(), nullable=False), sa.Column('screening', sa.JSON(), nullable=False),
        sa.Column('platform', sa.String(5), nullable=False), sa.Column('status', sa.String(16), nullable=False),
        sa.Column('review_note', sa.String(300), nullable=False), sa.Column('reviewed_by', sa.String(120), nullable=True),
        sa.Column('reports', sa.JSON(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.Column('closed_at', sa.BigInteger(), nullable=True))
    for c in ('poster_id', 'org_id', 'category', 'state', 'status', 'at', 'job_type'):
        op.create_index(f'ix_hiring_jobs_{c}', 'hiring_jobs', [c])
    op.create_table('hiring_applications',
        sa.Column('id', sa.String(40), primary_key=True),
        sa.Column('job_id', sa.String(40), sa.ForeignKey('hiring_jobs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('applicant_id', sa.String(40), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('status', sa.String(12), nullable=False), sa.Column('answers', sa.JSON(), nullable=False),
        sa.Column('cover_note', sa.String(2000), nullable=False), sa.Column('resume_url', sa.String(200), nullable=True),
        sa.Column('source', sa.String(8), nullable=False), sa.Column('consent_at', sa.BigInteger(), nullable=False),
        sa.Column('history', sa.JSON(), nullable=False), sa.Column('pruned', sa.Boolean(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.UniqueConstraint('job_id', 'applicant_id', name='uq_hiring_app_job_person'))
    for c in ('job_id', 'applicant_id', 'at'):
        op.create_index(f'ix_hiring_applications_{c}', 'hiring_applications', [c])
    op.create_index('ix_hiring_app_job_status', 'hiring_applications', ['job_id', 'status'])
    op.create_table('meetings',
        sa.Column('id', sa.String(40), primary_key=True), sa.Column('code', sa.String(16), nullable=False, unique=True),
        sa.Column('host_id', sa.String(40), sa.ForeignKey('users.id'), nullable=False), sa.Column('org_id', sa.String(40), nullable=True),
        sa.Column('kind', sa.String(12), nullable=False), sa.Column('title', sa.String(120), nullable=False), sa.Column('agenda', sa.Text(), nullable=False),
        sa.Column('starts_at', sa.BigInteger(), nullable=False), sa.Column('duration_min', sa.Integer(), nullable=False),
        sa.Column('mode', sa.String(10), nullable=False), sa.Column('place', sa.String(300), nullable=False),
        sa.Column('application_id', sa.String(40), nullable=True), sa.Column('status', sa.String(12), nullable=False),
        sa.Column('recording', sa.Boolean(), nullable=False), sa.Column('minutes', sa.Text(), nullable=False), sa.Column('action_items', sa.JSON(), nullable=False),
        sa.Column('reminded', sa.Boolean(), nullable=False), sa.Column('pruned', sa.Boolean(), nullable=False),
        sa.Column('at', sa.BigInteger(), nullable=False), sa.Column('updated_at', sa.BigInteger(), nullable=False))
    for c in ('host_id', 'org_id', 'starts_at', 'application_id', 'status'):
        op.create_index(f'ix_meetings_{c}', 'meetings', [c])
    op.create_table('meeting_participants',
        sa.Column('meeting_id', sa.String(40), sa.ForeignKey('meetings.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.String(40), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('role', sa.String(10), nullable=False), sa.Column('response', sa.String(10), nullable=False),
        sa.Column('proposed_at', sa.BigInteger(), nullable=True), sa.Column('recording_consent', sa.Boolean(), nullable=True),
        sa.Column('attended', sa.Boolean(), nullable=True), sa.Column('joined_at', sa.BigInteger(), nullable=True), sa.Column('feedback', sa.JSON(), nullable=True))
    op.create_index('ix_meeting_participants_user_id', 'meeting_participants', ['user_id'])


def downgrade() -> None:
    op.drop_table('meeting_participants')
    op.drop_table('meetings')
    op.drop_table('hiring_applications')
    op.drop_table('hiring_jobs')

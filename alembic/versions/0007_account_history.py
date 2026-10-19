"""One journey start, three onboarding questions, and a Not sure yet interest.

Revision ID: 0007_account_history
Revises: 0005_survey_questions
Create Date: 2026-10-19

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0007_account_history"
down_revision: Union[str, Sequence[str], None] = "0005_survey_questions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JOURNEY = "11111111-1111-4111-8111-111111111104"
_INTERESTS = "11111111-1111-4111-8111-111111111103"
_NOT_SURE = "11111111-1111-4111-8111-111111113109"


def upgrade() -> None:
    op.execute(
        """
        UPDATE users AS account
        SET tracking_started_on = (
            SELECT MIN(entry_date)
            FROM diary_entries
            WHERE diary_entries.user_id = account.id
        )
        """
    )
    op.execute(
        f"""
        UPDATE survey_questions
        SET is_active = false
        WHERE id = '{_JOURNEY}'
        """
    )
    op.execute(
        f"""
        INSERT INTO survey_options
            (id, question_id, label, emoji, sort_order, is_active, clears_others)
        SELECT
            '{_NOT_SURE}',
            '{_INTERESTS}',
            'Not sure yet',
            NULL,
            9,
            true,
            true
        WHERE NOT EXISTS (
            SELECT 1 FROM survey_options
            WHERE question_id = '{_INTERESTS}' AND label = 'Not sure yet'
        )
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        DELETE FROM survey_options
        WHERE id = '{_NOT_SURE}'
        """
    )
    op.execute(
        f"""
        UPDATE survey_questions
        SET is_active = true
        WHERE id = '{_JOURNEY}'
        """
    )

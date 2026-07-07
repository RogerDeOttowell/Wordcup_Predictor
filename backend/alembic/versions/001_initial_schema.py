"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-07-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # teams table
    op.create_table(
        'teams',
        sa.Column('id', sa.Text(), primary_key=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('name_cn', sa.Text(), server_default=''),
        sa.Column('fifa_code', sa.Text(), server_default=''),
        sa.Column('confederation', sa.Text(), server_default=''),
        sa.Column('fifa_ranking', sa.Integer()),
        sa.Column('elo_rating', sa.Float()),
        sa.Column('group_name', sa.Text()),
        sa.Column('coach', sa.Text(), server_default=''),
        sa.Column('founded', sa.Integer()),
        sa.Column('world_cup_appearances', sa.Integer(), server_default='0'),
        sa.Column('world_cup_titles', sa.Integer(), server_default='0'),
        sa.Column('best_result', sa.Text(), server_default=''),
        sa.Column('last_appearance', sa.Integer()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP')),
    )

    # players table
    op.create_table(
        'players',
        sa.Column('id', sa.Text(), primary_key=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('name_cn', sa.Text(), server_default=''),
        sa.Column('team', sa.Text(), nullable=False),
        sa.Column('position', sa.Text(), server_default=''),
        sa.Column('club', sa.Text(), server_default=''),
        sa.Column('age', sa.Integer()),
        sa.Column('caps', sa.Integer(), server_default='0'),
        sa.Column('goals', sa.Integer(), server_default='0'),
        sa.Column('market_value', sa.Text()),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP')),
    )

    # historical_matches table
    op.create_table(
        'historical_matches',
        sa.Column('id', sa.Text(), primary_key=True),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('stage', sa.Text(), nullable=False),
        sa.Column('date', sa.Text(), server_default=''),
        sa.Column('home_team', sa.Text(), nullable=False),
        sa.Column('away_team', sa.Text(), nullable=False),
        sa.Column('home_score', sa.Integer()),
        sa.Column('away_score', sa.Integer()),
        sa.Column('home_pen', sa.Integer()),
        sa.Column('away_pen', sa.Integer()),
        sa.Column('venue', sa.Text(), server_default=''),
        sa.Column('city', sa.Text(), server_default=''),
        sa.Column('attendance', sa.Integer()),
        sa.Column('competition', sa.Text(), server_default='worldcup'),
    )

    # world_cup_editions table
    op.create_table(
        'world_cup_editions',
        sa.Column('year', sa.Integer(), primary_key=True),
        sa.Column('host', sa.Text(), server_default=''),
        sa.Column('champion', sa.Text(), server_default=''),
        sa.Column('runner_up', sa.Text(), server_default=''),
        sa.Column('third', sa.Text(), server_default=''),
        sa.Column('fourth', sa.Text(), server_default=''),
        sa.Column('goals_scored', sa.Integer(), server_default='0'),
        sa.Column('matches_played', sa.Integer(), server_default='0'),
        sa.Column('top_scorer', sa.Text(), server_default=''),
        sa.Column('top_scorer_goals', sa.Integer(), server_default='0'),
    )

    # groups_2026 table
    op.create_table(
        'groups_2026',
        sa.Column('id', sa.Text(), primary_key=True),
        sa.Column('group_name', sa.Text(), nullable=False),
        sa.Column('teams', sa.Text(), nullable=False),
        sa.Column('matches', sa.Text(), server_default='[]'),
    )

    # match_schedule table
    op.create_table(
        'match_schedule',
        sa.Column('match_id', sa.Text(), primary_key=True),
        sa.Column('stage', sa.Text(), nullable=False),
        sa.Column('match_number', sa.Integer()),
        sa.Column('team_a', sa.Text(), server_default=''),
        sa.Column('team_b', sa.Text(), server_default=''),
        sa.Column('date', sa.Text(), server_default=''),
        sa.Column('venue', sa.Text(), server_default=''),
        sa.Column('city', sa.Text(), server_default=''),
        sa.Column('group_name', sa.Text()),
    )

    # collection_log table
    op.create_table(
        'collection_log',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('collector', sa.Text(), nullable=False),
        sa.Column('status', sa.Text(), server_default='pending'),
        sa.Column('records_count', sa.Integer(), server_default='0'),
        sa.Column('message', sa.Text(), server_default=''),
        sa.Column('started_at', sa.DateTime(), server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('finished_at', sa.DateTime()),
    )

    # indexes
    op.create_index('idx_matches_year', 'historical_matches', ['year'])
    op.create_index('idx_matches_team', 'historical_matches', ['home_team'])
    op.create_index('idx_players_team', 'players', ['team'])
    op.create_index('idx_teams_ranking', 'teams', ['fifa_ranking'])


def downgrade() -> None:
    op.drop_index('idx_teams_ranking')
    op.drop_index('idx_players_team')
    op.drop_index('idx_matches_team')
    op.drop_index('idx_matches_year')
    op.drop_table('collection_log')
    op.drop_table('match_schedule')
    op.drop_table('groups_2026')
    op.drop_table('world_cup_editions')
    op.drop_table('historical_matches')
    op.drop_table('players')
    op.drop_table('teams')

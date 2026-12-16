"""WSGI entry point for the complete Умно mathematics site."""
from app import app, init_database
from ege_advanced import register_ege
from ege_mock import register_ege_mock

register_ege(app)
register_ege_mock(app)
from admin_editor import register_cms
register_cms(app)
from duel import register_duel
register_duel(app)
from game import register_game
register_game(app)
init_database()

"""Vercel entrypoint for the IA Channel Flask application."""
from app import app, db

# Requires a persistent PostgreSQL DATABASE_URL configured in Vercel.
# create_all is suitable for this small initial project; use migrations as it grows.
with app.app_context():
    db.create_all()

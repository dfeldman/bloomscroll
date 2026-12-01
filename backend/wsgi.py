"""Production WSGI entrypoint (gunicorn). Run with ONE worker process (threads for concurrency)
so the in-process feed scheduler starts exactly once:
    gunicorn -w 1 --threads 8 -b 0.0.0.0:8000 wsgi:app
"""
from app import create_app

app = create_app()

"""Development / simple-production entry point: `cd backend && .venv/bin/python run.py`."""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", 8000)),
        debug=os.environ.get("BLOOMSCROLL_DEBUG", "0") == "1",
        use_reloader=False,
        threaded=True,
    )

"""Application factory da API Flask."""
import os

from flask import Flask, jsonify

from config import config
from extensions import db, migrate


def create_app(config_name=None):
    config_name = config_name or os.getenv("FLASK_ENV", "default")

    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    db.init_app(app)
    # compare_type: detecta mudanças de tipo de coluna no autogenerate.
    migrate.init_app(app, db, compare_type=True)

    # Importa os modelos para registrá-los no metadata (usado pelo Alembic).
    import models  # noqa: F401

    @app.get("/health")
    def health():
        return jsonify(status="ok", stage="planning"), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

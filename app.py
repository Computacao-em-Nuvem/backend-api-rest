"""Application factory da API Flask."""
import os

from flask import Flask, jsonify

from config import config
from extensions import db


def create_app(config_name=None):
    config_name = config_name or os.getenv("FLASK_ENV", "default")

    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    db.init_app(app)

    @app.get("/health")
    def health():
        return jsonify(status="ok", stage="planning"), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

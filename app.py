import os

from flasgger import Swagger
from flask import Flask, make_response, request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from config import config
from extensions import db, jwt, migrate
from responses import error_response, success_response

SWAGGER_CONFIG = {
    "headers": [],
    "specs": [
        {
            "endpoint": "apispec_1",
            "route": "/apispec_1.json",
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/docs/",
}

SWAGGER_TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "FSA Hardware & Peripherals — API REST de Catálogo e Estoque",
        "description": (
            "API REST containerizada (Flask + Gunicorn + Docker) conectada ao "
            "Supabase PostgreSQL, com autenticação JWT e controle transacional de estoque."
        ),
        "version": "1.0.0",
    },
    "securityDefinitions": {
        "Bearer": {
            "type": "apiKey",
            "name": "Authorization",
            "in": "header",
            "description": "Informe o token no formato: Bearer <access_token>",
        }
    },
}


def _configure_cors(app: Flask) -> None:
    @app.before_request
    def _handle_preflight():
        if request.method == "OPTIONS":
            return make_response("", 200)
        return None

    @app.after_request
    def _add_cors_headers(response):
        allowed_origins = app.config.get("CORS_ORIGINS", ["*"])
        request_origin = request.headers.get("Origin")

        if "*" in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = "*"
        elif request_origin and request_origin in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = request_origin
            response.headers["Vary"] = "Origin"

        response.headers["Access-Control-Allow-Methods"] = (
            "GET, POST, PUT, DELETE, OPTIONS"
        )
        response.headers["Access-Control-Allow-Headers"] = (
            "Content-Type, Authorization"
        )
        response.headers["Access-Control-Max-Age"] = "600"
        return response


def _register_error_handlers(app: Flask) -> None:
    @jwt.unauthorized_loader
    def _missing_token(reason: str):
        return error_response("UNAUTHORIZED", "Token de autenticação ausente.", 401)

    @jwt.invalid_token_loader
    def _invalid_token(reason: str):
        return error_response("INVALID_TOKEN", "Token de autenticação inválido.", 401)

    @jwt.expired_token_loader
    def _expired_token(_jwt_header, _jwt_payload):
        return error_response("TOKEN_EXPIRED", "Token de autenticação expirado.", 401)

    @app.errorhandler(HTTPException)
    def _handle_http_exception(exc: HTTPException):
        code = (exc.name or "HTTP_ERROR").upper().replace(" ", "_")
        return error_response(code, exc.description or exc.name, exc.code or 500)

    @app.errorhandler(Exception)
    def _handle_unexpected_exception(exc: Exception):
        app.logger.exception("Erro interno não tratado: %s", exc)
        return error_response("INTERNAL_ERROR", "Erro interno do servidor.", 500)


def create_app(config_name=None):
    config_name = config_name or os.getenv("FLASK_ENV", "default")

    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    db.init_app(app)
    migrate.init_app(app, db, compare_type=True)
    jwt.init_app(app)
    Swagger(app, config=SWAGGER_CONFIG, template=SWAGGER_TEMPLATE)

    # Importa os modelos para registrá-los no metadata (usado pelo Alembic).
    import models  # noqa: F401
    from routes.auth import auth_bp
    from routes.categories import categories_bp
    from routes.products import products_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(categories_bp)
    app.register_blueprint(products_bp)
    _configure_cors(app)
    _register_error_handlers(app)

    @app.get("/health")
    def health():
        """Verificação de saúde da API e conexão com o banco
        ---
        tags:
          - Operação
        responses:
          200:
            description: API saudável
          503:
            description: Falha na conexão com o banco de dados
        """
        db_status = "ok"
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            db_status = "error"
            return error_response(
                "DATABASE_UNAVAILABLE",
                "Falha ao conectar ao banco de dados.",
                503,
                details={"status": "degraded", "database": db_status},
            )

        return success_response(
            {
                "status": "ok",
                "database": db_status,
                "environment": config_name,
            },
            200,
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

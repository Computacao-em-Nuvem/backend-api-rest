"""Blueprint de autenticação: cadastro, login (emissão de JWT) e perfil."""
import re

from flask import Blueprint, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import User
from responses import error_response, success_response

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


@auth_bp.post("/register")
def register():
    """Cadastrar novo operador
    ---
    tags:
      - Autenticação
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - email
            - password
          properties:
            name:
              type: string
              example: Ana Silva
            email:
              type: string
              example: ana@fsahardware.com
            password:
              type: string
              example: senha-segura-123
    responses:
      201:
        description: Usuário criado com sucesso
      400:
        description: Dados inválidos
      409:
        description: Email já cadastrado
    """
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password")
    name = str(data.get("name") or "").strip() or (email.split("@")[0] if "@" in email else "")

    if not EMAIL_RE.match(email):
        return error_response("VALIDATION_ERROR", "Informe um email válido.", 400)
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        return error_response(
            "VALIDATION_ERROR",
            f"A senha deve ter ao menos {MIN_PASSWORD_LENGTH} caracteres.",
            400,
        )
    if User.query.filter_by(email=email).first():
        return error_response("CONFLICT", "Email já cadastrado.", 409)

    # O papel não vem do cliente: todo autocadastro é "operator".
    user = User(name=name, email=email, role="operator")
    user.set_password(password)  # hash via werkzeug.security (scrypt/pbkdf2)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:  # corrida entre a checagem acima e o INSERT
        db.session.rollback()
        return error_response("CONFLICT", "Email já cadastrado.", 409)

    return success_response(user.to_dict(), 201)


@auth_bp.post("/login")
def login():
    """Autenticar usuário e emitir token JWT
    ---
    tags:
      - Autenticação
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - email
            - password
          properties:
            email:
              type: string
              example: ana@fsahardware.com
            password:
              type: string
              example: senha-segura-123
    responses:
      200:
        description: Token JWT emitido com sucesso
      401:
        description: Credenciais inválidas
    """
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password")

    user = User.query.filter_by(email=email).first() if email else None
    # Mesma mensagem para email inexistente e senha errada (evita enumeração).
    if user is None or not isinstance(password, str) or not user.check_password(password):
        return error_response("INVALID_CREDENTIALS", "Credenciais inválidas.", 401)

    # O "sub" do JWT precisa ser string; o papel vai como claim adicional.
    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return success_response(
        {"access_token": token, "token_type": "Bearer", "user": user.to_dict()},
        200,
    )


@auth_bp.get("/profile")
@jwt_required()
def profile():
    """Consultar perfil do usuário autenticado
    ---
    tags:
      - Autenticação
    security:
      - Bearer: []
    responses:
      200:
        description: Dados do usuário autenticado
      401:
        description: Token ausente ou inválido
      404:
        description: Usuário não encontrado
    """
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:  # token válido de um usuário removido
        return error_response("NOT_FOUND", "Usuário não encontrado.", 404)
    return success_response(user.to_dict(), 200)

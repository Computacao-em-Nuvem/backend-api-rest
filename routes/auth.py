"""Blueprint de autenticação: cadastro, login (emissão de JWT) e perfil."""
import re

from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


def _error(message, status):
    return jsonify(error=message), status


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password")
    name = str(data.get("name") or "").strip() or email.split("@")[0]

    if not EMAIL_RE.match(email):
        return _error("Informe um email válido.", 400)
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        return _error(f"A senha deve ter ao menos {MIN_PASSWORD_LENGTH} caracteres.", 400)
    if User.query.filter_by(email=email).first():
        return _error("Email já cadastrado.", 409)

    # O papel não vem do cliente: todo autocadastro é "operator".
    user = User(name=name, email=email, role="operator")
    user.set_password(password)  # hash via werkzeug.security (scrypt/pbkdf2)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:  # corrida entre a checagem acima e o INSERT
        db.session.rollback()
        return _error("Email já cadastrado.", 409)

    return jsonify(user.to_dict()), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password")

    user = User.query.filter_by(email=email).first() if email else None
    # Mesma mensagem para email inexistente e senha errada (evita enumeração).
    if user is None or not isinstance(password, str) or not user.check_password(password):
        return _error("Credenciais inválidas.", 401)

    # O "sub" do JWT precisa ser string; o papel vai como claim adicional.
    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return jsonify(access_token=token, token_type="Bearer"), 200


@auth_bp.get("/profile")
@jwt_required()
def profile():
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:  # token válido de um usuário removido
        return _error("Usuário não encontrado.", 404)
    return jsonify(user.to_dict()), 200

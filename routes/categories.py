"""Blueprint de categorias de produtos (CRUD)."""
from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Category, Product
from responses import error_response, success_response

categories_bp = Blueprint("categories", __name__, url_prefix="/api/v1/categories")

MAX_PER_PAGE = 100


def _parse_pagination():
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
    except ValueError:
        return None, None, error_response(
            "VALIDATION_ERROR",
            "Os parâmetros 'page' e 'per_page' devem ser números inteiros.",
            400,
        )
    if page < 1 or per_page < 1 or per_page > MAX_PER_PAGE:
        return None, None, error_response(
            "VALIDATION_ERROR",
            f"'page' deve ser >= 1 e 'per_page' deve estar entre 1 e {MAX_PER_PAGE}.",
            400,
        )
    return page, per_page, None


@categories_bp.get("")
def list_categories():
    """Listar categorias do catálogo
    ---
    tags:
      - Categorias
    parameters:
      - in: query
        name: q
        type: string
        required: false
        description: Filtro parcial pelo nome da categoria
      - in: query
        name: page
        type: integer
        default: 1
      - in: query
        name: per_page
        type: integer
        default: 20
    responses:
      200:
        description: Lista paginada de categorias
      400:
        description: Parâmetros de paginação inválidos
    """
    page, per_page, err = _parse_pagination()
    if err:
        return err

    query = Category.query
    search = (request.args.get("q") or "").strip()
    if search:
        query = query.filter(Category.name.ilike(f"%{search}%"))

    pagination = query.order_by(Category.name.asc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    meta = {
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
    }
    return success_response([cat.to_dict() for cat in pagination.items], 200, meta=meta)


@categories_bp.get("/<int:category_id>")
def get_category(category_id: int):
    """Consultar categoria por ID
    ---
    tags:
      - Categorias
    parameters:
      - in: path
        name: category_id
        type: integer
        required: true
    responses:
      200:
        description: Detalhes da categoria
      404:
        description: Categoria não encontrada
    """
    category = db.session.get(Category, category_id)
    if category is None:
        return error_response("NOT_FOUND", "Categoria não encontrada.", 404)
    return success_response(category.to_dict(), 200)


@categories_bp.post("")
@jwt_required()
def create_category():
    """Criar nova categoria
    ---
    tags:
      - Categorias
    security:
      - Bearer: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - name
          properties:
            name:
              type: string
              example: Periféricos
    responses:
      201:
        description: Categoria criada
      400:
        description: Nome inválido
      401:
        description: Token ausente ou inválido
      409:
        description: Categoria já existente
    """
    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    if not name or len(name) > 80:
        return error_response(
            "VALIDATION_ERROR",
            "O nome da categoria é obrigatório e deve ter até 80 caracteres.",
            400,
        )

    existing = Category.query.filter(func.lower(Category.name) == name.lower()).first()
    if existing:
        return error_response("CONFLICT", "Já existe uma categoria com esse nome.", 409)

    category = Category(name=name)
    db.session.add(category)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("CONFLICT", "Já existe uma categoria com esse nome.", 409)

    return success_response(category.to_dict(), 201)


@categories_bp.put("/<int:category_id>")
@jwt_required()
def update_category(category_id: int):
    """Atualizar categoria existente
    ---
    tags:
      - Categorias
    security:
      - Bearer: []
    parameters:
      - in: path
        name: category_id
        type: integer
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - name
          properties:
            name:
              type: string
              example: Mouses e Teclados
    responses:
      200:
        description: Categoria atualizada
      400:
        description: Nome inválido
      401:
        description: Token ausente ou inválido
      404:
        description: Categoria não encontrada
      409:
        description: Nome já utilizado por outra categoria
    """
    category = db.session.get(Category, category_id)
    if category is None:
        return error_response("NOT_FOUND", "Categoria não encontrada.", 404)

    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    if not name or len(name) > 80:
        return error_response(
            "VALIDATION_ERROR",
            "O nome da categoria é obrigatório e deve ter até 80 caracteres.",
            400,
        )

    duplicate = Category.query.filter(
        func.lower(Category.name) == name.lower(), Category.id != category_id
    ).first()
    if duplicate:
        return error_response("CONFLICT", "Já existe uma categoria com esse nome.", 409)

    category.name = name
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("CONFLICT", "Já existe uma categoria com esse nome.", 409)

    return success_response(category.to_dict(), 200)


@categories_bp.delete("/<int:category_id>")
@jwt_required()
def delete_category(category_id: int):
    """Remover categoria sem produtos vinculados
    ---
    tags:
      - Categorias
    security:
      - Bearer: []
    parameters:
      - in: path
        name: category_id
        type: integer
        required: true
    responses:
      200:
        description: Categoria removida
      401:
        description: Token ausente ou inválido
      404:
        description: Categoria não encontrada
      409:
        description: Categoria possui produtos vinculados
    """
    category = db.session.get(Category, category_id)
    if category is None:
        return error_response("NOT_FOUND", "Categoria não encontrada.", 404)

    has_products = Product.query.filter_by(category_id=category_id).first() is not None
    if has_products:
        return error_response(
            "CONFLICT",
            "Não é possível remover uma categoria que possui produtos vinculados.",
            409,
        )

    db.session.delete(category)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response(
            "CONFLICT",
            "Não é possível remover uma categoria que possui produtos vinculados.",
            409,
        )

    return success_response({"id": category_id, "deleted": True}, 200)

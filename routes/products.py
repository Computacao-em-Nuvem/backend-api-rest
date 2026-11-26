"""Blueprint de produtos e movimentação transacional de estoque."""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from extensions import db
from models import Category, Inventory, Product, StockMovement, User
from responses import error_response, success_response

products_bp = Blueprint("products", __name__, url_prefix="/api/v1/products")

MAX_PER_PAGE = 100
MAX_PRICE = Decimal("99999999.99")


def _parse_decimal(value, field_name: str):
    if value is None or isinstance(value, bool):
        return None, f"Campo '{field_name}' inválido."
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None, f"Campo '{field_name}' deve ser um número válido."
    if not dec.is_finite() or dec < 0 or dec > MAX_PRICE:
        return None, f"Campo '{field_name}' deve ser maior ou igual a zero."
    return dec.quantize(Decimal("0.01")), None


def _parse_int(value, field_name: str, minimum: int = 0):
    if isinstance(value, bool) or not isinstance(value, int):
        return None, f"Campo '{field_name}' deve ser um número inteiro."
    if value < minimum:
        return None, f"Campo '{field_name}' deve ser >= {minimum}."
    return value, None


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


@products_bp.get("")
def list_products():
    """Listar produtos do catálogo com paginação e filtros
    ---
    tags:
      - Produtos
    parameters:
      - in: query
        name: q
        type: string
        required: false
        description: Busca parcial por nome ou SKU
      - in: query
        name: category_id
        type: integer
        required: false
      - in: query
        name: min_price
        type: number
        required: false
      - in: query
        name: max_price
        type: number
        required: false
      - in: query
        name: include_inactive
        type: boolean
        default: false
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
        description: Lista paginada de produtos com saldo de estoque
      400:
        description: Filtros ou paginação inválidos
    """
    page, per_page, err = _parse_pagination()
    if err:
        return err

    query = Product.query.options(joinedload(Product.category), joinedload(Product.inventory))

    include_inactive = (request.args.get("include_inactive") or "false").strip().lower()
    if include_inactive not in ("true", "1", "yes"):
        query = query.filter(Product.active.is_(True))

    search = (request.args.get("q") or "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)))

    raw_category_id = request.args.get("category_id")
    if raw_category_id is not None and raw_category_id != "":
        try:
            category_id = int(raw_category_id)
        except ValueError:
            return error_response("VALIDATION_ERROR", "'category_id' deve ser um inteiro.", 400)
        query = query.filter(Product.category_id == category_id)

    raw_min_price = request.args.get("min_price")
    if raw_min_price is not None and raw_min_price != "":
        min_price, price_err = _parse_decimal(raw_min_price, "min_price")
        if price_err:
            return error_response("VALIDATION_ERROR", price_err, 400)
        query = query.filter(Product.price >= min_price)

    raw_max_price = request.args.get("max_price")
    if raw_max_price is not None and raw_max_price != "":
        max_price, price_err = _parse_decimal(raw_max_price, "max_price")
        if price_err:
            return error_response("VALIDATION_ERROR", price_err, 400)
        query = query.filter(Product.price <= max_price)

    pagination = query.order_by(Product.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    meta = {
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
    }
    return success_response([item.to_dict() for item in pagination.items], 200, meta=meta)


@products_bp.get("/<int:product_id>")
def get_product(product_id: int):
    """Consultar produto por ID
    ---
    tags:
      - Produtos
    parameters:
      - in: path
        name: product_id
        type: integer
        required: true
    responses:
      200:
        description: Detalhes do produto e saldo atual
      404:
        description: Produto não encontrado
    """
    product = (
        Product.query.options(joinedload(Product.category), joinedload(Product.inventory))
        .filter_by(id=product_id)
        .first()
    )
    if product is None:
        return error_response("NOT_FOUND", "Produto não encontrado.", 404)
    return success_response(product.to_dict(), 200)


@products_bp.post("")
@jwt_required()
def create_product():
    """Cadastrar produto e saldo inicial de estoque
    ---
    tags:
      - Produtos
    security:
      - Bearer: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - sku
            - name
            - price
            - category_id
          properties:
            sku:
              type: string
              example: MOUSE-001
            name:
              type: string
              example: Mouse Gamer RGB 16000 DPI
            price:
              type: number
              example: 149.90
            category_id:
              type: integer
              example: 1
            quantity:
              type: integer
              default: 0
              example: 20
    responses:
      201:
        description: Produto e estoque inicial criados
      400:
        description: Dados inválidos
      401:
        description: Token ausente ou inválido
      404:
        description: Categoria informada não encontrada
      409:
        description: SKU já cadastrado
    """
    data = request.get_json(silent=True) or {}

    sku = str(data.get("sku") or "").strip().upper()
    name = str(data.get("name") or "").strip()
    if not sku or len(sku) > 50:
        return error_response(
            "VALIDATION_ERROR",
            "O campo 'sku' é obrigatório e deve ter até 50 caracteres.",
            400,
        )
    if not name or len(name) > 150:
        return error_response(
            "VALIDATION_ERROR",
            "O campo 'name' é obrigatório e deve ter até 150 caracteres.",
            400,
        )

    price, price_err = _parse_decimal(data.get("price"), "price")
    if price_err:
        return error_response("VALIDATION_ERROR", price_err, 400)

    category_id, cat_err = _parse_int(data.get("category_id"), "category_id", minimum=1)
    if cat_err:
        return error_response("VALIDATION_ERROR", cat_err, 400)

    quantity = 0
    if "quantity" in data and data["quantity"] is not None:
        quantity, qty_err = _parse_int(data.get("quantity"), "quantity", minimum=0)
        if qty_err:
            return error_response("VALIDATION_ERROR", qty_err, 400)

    category = db.session.get(Category, category_id)
    if category is None:
        return error_response("NOT_FOUND", "Categoria informada não encontrada.", 404)

    if Product.query.filter_by(sku=sku).first():
        return error_response("CONFLICT", "Já existe um produto cadastrado com este SKU.", 409)

    user_id = int(get_jwt_identity())
    if quantity > 0 and db.session.get(User, user_id) is None:
        return error_response("UNAUTHORIZED", "Usuário do token não encontrado.", 401)

    product = Product(sku=sku, name=name, price=price, category_id=category_id, active=True)
    product.inventory = Inventory(quantity=quantity)
    db.session.add(product)
    try:
        db.session.flush()
        if quantity > 0:
            db.session.add(
                StockMovement(
                    product_id=product.id,
                    user_id=user_id,
                    type="IN",
                    quantity=quantity,
                )
            )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("CONFLICT", "Já existe um produto cadastrado com este SKU.", 409)

    return success_response(product.to_dict(), 201)


@products_bp.put("/<int:product_id>")
@jwt_required()
def update_product(product_id: int):
    """Atualizar dados cadastrais de um produto
    ---
    tags:
      - Produtos
    security:
      - Bearer: []
    parameters:
      - in: path
        name: product_id
        type: integer
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            sku:
              type: string
              example: MOUSE-001
            name:
              type: string
              example: Mouse Gamer Pro
            price:
              type: number
              example: 179.90
            category_id:
              type: integer
              example: 1
            active:
              type: boolean
              example: true
    responses:
      200:
        description: Produto atualizado
      400:
        description: Dados inválidos
      401:
        description: Token ausente ou inválido
      404:
        description: Produto ou categoria não encontrados
      409:
        description: SKU já utilizado por outro produto
    """
    product = (
        Product.query.options(joinedload(Product.category), joinedload(Product.inventory))
        .filter_by(id=product_id)
        .first()
    )
    if product is None:
        return error_response("NOT_FOUND", "Produto não encontrado.", 404)

    data = request.get_json(silent=True) or {}
    if not data:
        return error_response("VALIDATION_ERROR", "Informe ao menos um campo para atualizar.", 400)

    if "quantity" in data:
        return error_response(
            "VALIDATION_ERROR",
            "Use POST /api/v1/products/<id>/stock para movimentar o estoque.",
            400,
        )

    if "sku" in data:
        sku = str(data.get("sku") or "").strip().upper()
        if not sku or len(sku) > 50:
            return error_response(
                "VALIDATION_ERROR",
                "O campo 'sku' não pode ser vazio e deve ter até 50 caracteres.",
                400,
            )
        duplicate = Product.query.filter(Product.sku == sku, Product.id != product_id).first()
        if duplicate:
            return error_response("CONFLICT", "SKU já utilizado por outro produto.", 409)
        product.sku = sku

    if "name" in data:
        name = str(data.get("name") or "").strip()
        if not name or len(name) > 150:
            return error_response(
                "VALIDATION_ERROR",
                "O campo 'name' não pode ser vazio e deve ter até 150 caracteres.",
                400,
            )
        product.name = name

    if "price" in data:
        price, price_err = _parse_decimal(data.get("price"), "price")
        if price_err:
            return error_response("VALIDATION_ERROR", price_err, 400)
        product.price = price

    if "category_id" in data:
        category_id, cat_err = _parse_int(data.get("category_id"), "category_id", minimum=1)
        if cat_err:
            return error_response("VALIDATION_ERROR", cat_err, 400)
        category = db.session.get(Category, category_id)
        if category is None:
            return error_response("NOT_FOUND", "Categoria informada não encontrada.", 404)
        product.category_id = category_id

    if "active" in data:
        if not isinstance(data["active"], bool):
            return error_response("VALIDATION_ERROR", "O campo 'active' deve ser booleano.", 400)
        product.active = data["active"]

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("CONFLICT", "SKU já utilizado por outro produto.", 409)

    db.session.refresh(product)
    return success_response(product.to_dict(), 200)


@products_bp.delete("/<int:product_id>")
@jwt_required()
def delete_product(product_id: int):
    """Inativar produto (exclusão lógica preservando histórico)
    ---
    tags:
      - Produtos
    security:
      - Bearer: []
    parameters:
      - in: path
        name: product_id
        type: integer
        required: true
    responses:
      200:
        description: Produto inativado com sucesso
      401:
        description: Token ausente ou inválido
      404:
        description: Produto não encontrado
    """
    product = (
        Product.query.options(joinedload(Product.category), joinedload(Product.inventory))
        .filter_by(id=product_id)
        .first()
    )
    if product is None:
        return error_response("NOT_FOUND", "Produto não encontrado.", 404)

    product.active = False
    db.session.commit()
    return success_response(product.to_dict(), 200)


@products_bp.post("/<int:product_id>/stock")
@jwt_required()
def move_stock(product_id: int):
    """Registrar entrada (IN) ou saída (OUT) transacional de estoque
    ---
    tags:
      - Estoque
    security:
      - Bearer: []
    parameters:
      - in: path
        name: product_id
        type: integer
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - type
            - quantity
          properties:
            type:
              type: string
              enum: [IN, OUT]
              example: OUT
            quantity:
              type: integer
              example: 5
    responses:
      201:
        description: Movimentação registrada e saldo atualizado
      400:
        description: Dados inválidos ou produto inativo
      401:
        description: Token ausente ou inválido
      404:
        description: Produto não encontrado
      409:
        description: Estoque insuficiente para saída
    """
    data = request.get_json(silent=True) or {}
    movement_type = str(data.get("type") or "").strip().upper()
    if movement_type not in ("IN", "OUT"):
        return error_response(
            "VALIDATION_ERROR",
            "O campo 'type' deve ser 'IN' (entrada) ou 'OUT' (saída).",
            400,
        )

    quantity, qty_err = _parse_int(data.get("quantity"), "quantity", minimum=1)
    if qty_err:
        return error_response("VALIDATION_ERROR", qty_err, 400)

    user_id = int(get_jwt_identity())
    if db.session.get(User, user_id) is None:
        return error_response("UNAUTHORIZED", "Usuário do token não encontrado.", 401)

    product = db.session.get(Product, product_id)
    if product is None:
        return error_response("NOT_FOUND", "Produto não encontrado.", 404)
    if not product.active:
        return error_response(
            "VALIDATION_ERROR",
            "Não é permitido movimentar estoque de um produto inativo.",
            400,
        )

    # Lock pessimista no registro de estoque para evitar corrida em saídas simultâneas (ACID).
    inventory = (
        db.session.query(Inventory)
        .filter(Inventory.product_id == product_id)
        .with_for_update()
        .first()
    )
    if inventory is None:
        inventory = Inventory(product_id=product_id, quantity=0)
        db.session.add(inventory)
        db.session.flush()

    if movement_type == "OUT" and inventory.quantity < quantity:
        db.session.rollback()
        return error_response(
            "INSUFFICIENT_STOCK",
            f"Estoque insuficiente. Saldo disponível: {inventory.quantity}.",
            409,
        )

    inventory.quantity = (
        inventory.quantity + quantity if movement_type == "IN" else inventory.quantity - quantity
    )
    movement = StockMovement(
        product_id=product_id,
        user_id=user_id,
        type=movement_type,
        quantity=quantity,
    )
    db.session.add(movement)
    db.session.commit()

    return success_response(
        {
            "product_id": product.id,
            "sku": product.sku,
            "quantity": inventory.quantity,
            "movement": movement.to_dict(),
        },
        201,
    )


@products_bp.get("/<int:product_id>/stock/movements")
@jwt_required()
def list_stock_movements(product_id: int):
    """Listar histórico auditável de movimentações de estoque de um produto
    ---
    tags:
      - Estoque
    security:
      - Bearer: []
    parameters:
      - in: path
        name: product_id
        type: integer
        required: true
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
        description: Histórico paginado de entradas e saídas
      401:
        description: Token ausente ou inválido
      404:
        description: Produto não encontrado
    """
    product = db.session.get(Product, product_id)
    if product is None:
        return error_response("NOT_FOUND", "Produto não encontrado.", 404)

    page, per_page, err = _parse_pagination()
    if err:
        return err

    pagination = (
        StockMovement.query.filter_by(product_id=product_id)
        .order_by(StockMovement.id.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )
    meta = {
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
    }
    return success_response([m.to_dict() for m in pagination.items], 200, meta=meta)

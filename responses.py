"""Helpers para padronizar envelopes JSON de sucesso e erro da API."""
from flask import jsonify


def success_response(data, status: int = 200, meta: dict | None = None):
    payload = {"data": data}
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status


def error_response(code: str, message: str, status: int = 400, details: dict | None = None):
    error_body = {"code": code, "message": message}
    if details is not None:
        error_body["details"] = details
    return jsonify({"error": error_body}), status

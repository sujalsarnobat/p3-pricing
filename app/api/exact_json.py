"""Parse decimal JSON literals without introducing binary floating point."""
import json
from decimal import Decimal
from fastapi import Request
from app.engine.model import ValidationFailure


def _reject_constant(value):
    raise ValueError(f'invalid JSON constant: {value}')


def parse_object(raw: bytes) -> dict:
    try:
        body = json.loads(raw, parse_float=Decimal, parse_constant=_reject_constant)
    except (ValueError, UnicodeError):
        raise ValidationFailure(['body is not valid JSON']) from None
    if not isinstance(body, dict):
        raise ValidationFailure(['body must be a JSON object'])
    return body


async def decimal_body(request: Request) -> dict:
    return parse_object(await request.body())


def json_compatible(value):
    """Call after validation: Decimal values persist as exact strings."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return [json_compatible(x) for x in value]
    if isinstance(value, dict):
        return {k: json_compatible(v) for k, v in value.items()}
    return value


OBJECT_BODY = {'requestBody': {'required': True, 'content': {
    'application/json': {'schema': {'type': 'object'}}}}}

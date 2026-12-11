import base64
import hashlib
import hmac
import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import tuple_

from app.core.errors import APIError


class CursorPager:
    def __init__(self, secret: str):
        self.key = secret.encode()

    def scope_hash(self, scope):
        return hashlib.sha256(scope.encode()).hexdigest()

    def encode(self, scope, row, order_column):
        body = json.dumps(
            {
                "scope": self.scope_hash(scope),
                "at": getattr(row, order_column.key).isoformat(),
                "id": str(row.id),
            },
            separators=(",", ":"),
        ).encode()
        signature = hmac.new(self.key, body, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(signature + body).decode()

    def decode(self, token, scope):
        try:
            raw = base64.b64decode(token, altchars=b"-_", validate=True)
            signature, body = raw[:32], raw[32:]
            if not hmac.compare_digest(
                signature, hmac.new(self.key, body, hashlib.sha256).digest()
            ):
                raise ValueError()
            value = json.loads(body)
            if value["scope"] != self.scope_hash(scope):
                raise ValueError()
            stamp = datetime.fromisoformat(value["at"])
            if stamp.tzinfo is None:
                raise ValueError()
            return stamp, UUID(value["id"])
        except (ValueError, KeyError, TypeError):
            raise APIError(400, "INVALID_CURSOR", "Cursor is invalid for these filters") from None

    def page(self, session, stmt, model, query, scope, order_column=None):
        order_column = order_column if order_column is not None else model.created_at
        if query.cursor:
            stamp, identifier = self.decode(query.cursor, scope)
            stmt = stmt.where(tuple_(order_column, model.id) > tuple_(stamp, identifier))
        rows = list(session.scalars(stmt.order_by(order_column, model.id).limit(query.limit + 1)))
        next_cursor = None
        if len(rows) > query.limit:
            rows = rows[: query.limit]
            next_cursor = self.encode(scope, rows[-1], order_column)
        return rows, next_cursor

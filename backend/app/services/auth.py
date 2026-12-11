from datetime import UTC, datetime

from app.core.errors import APIError
from app.core.security import dummy_hash, issue_session, password_hasher
from app.models import SystemAuditLog, User, UserPreference
from app.repositories.read import ReadRepository


class AuthService:
    def __init__(self, session, settings):
        self.session, self.settings = session, settings
        self.repo = ReadRepository(session)

    def audit(self, user, action, request_id):
        self.session.add(
            SystemAuditLog(
                actor_id=user.id,
                action=action,
                resource_type="user",
                resource_id=user.id,
                request_id=request_id,
                occurred_at=datetime.now(UTC),
                redacted_details={},
            )
        )

    def register(self, payload, request_id):
        email = str(payload.email).lower()
        if self.repo.user_by_email(email):
            raise APIError(409, "EMAIL_EXISTS", "An account with this email already exists")
        user = User(
            email=email,
            display_name=payload.display_name,
            password_hash=password_hasher.hash(payload.password.get_secret_value()),
        )
        self.session.add(user)
        self.session.flush()
        self.session.add(UserPreference(user_id=user.id))
        self.audit(user, "user.register", request_id)
        self.session.commit()
        return user

    def login(self, payload, request_id):
        user = self.repo.user_by_email(str(payload.email))
        valid = password_hasher.verify(
            payload.password.get_secret_value(), user.password_hash if user else dummy_hash
        )
        if not user or not valid or not user.active:
            raise APIError(401, "INVALID_CREDENTIALS", "Email or password is invalid")
        tokens, refresh = issue_session(self.session, user, self.settings)
        self.audit(user, "user.login", request_id)
        self.session.commit()
        return tokens, refresh

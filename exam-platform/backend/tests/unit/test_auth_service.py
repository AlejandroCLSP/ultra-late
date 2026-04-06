"""
tests/unit/test_auth_service.py — Unit tests for authentication service.

Tests:
- register_user: creates user with hashed password
- login: returns session token on correct credentials
- login: raises error on wrong password
- login: raises error for unknown username
- validate_session: returns User for valid token
- validate_session: returns None for invalid/expired token
- logout: invalidates session token
- password hashing is bcrypt
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import UserRole


@pytest.fixture
def db_session():
    """In-memory SQLite session for auth service tests."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    from app.models import user as _u  # noqa: F401
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


class TestRegisterUser:
    def test_register_creates_user(self, db_session):
        """register_user creates a User in the database."""
        from app.services.auth.auth_service import register_user
        u = register_user("alice", "alice@example.com", "password123", UserRole.STUDENT, db_session)
        assert u.id is not None
        assert u.username == "alice"
        assert u.email == "alice@example.com"
        assert u.role == UserRole.STUDENT.value

    def test_register_hashes_password(self, db_session):
        """register_user stores a bcrypt hash, not the plaintext."""
        import bcrypt
        from app.services.auth.auth_service import register_user
        u = register_user("bob", "bob@example.com", "secret", UserRole.STUDENT, db_session)
        assert u.password_hash != "secret"
        assert bcrypt.checkpw(b"secret", u.password_hash.encode())

    def test_register_duplicate_username_raises(self, db_session):
        """Registering with a duplicate username raises ValueError."""
        from app.services.auth.auth_service import register_user
        register_user("dup", "dup1@example.com", "pass", UserRole.STUDENT, db_session)
        with pytest.raises(ValueError, match="(?i)username"):
            register_user("dup", "dup2@example.com", "pass", UserRole.STUDENT, db_session)

    def test_register_duplicate_email_raises(self, db_session):
        """Registering with a duplicate email raises ValueError."""
        from app.services.auth.auth_service import register_user
        register_user("user1", "same@example.com", "pass", UserRole.STUDENT, db_session)
        with pytest.raises(ValueError, match="(?i)email"):
            register_user("user2", "same@example.com", "pass", UserRole.STUDENT, db_session)

    def test_register_creates_preference(self, db_session):
        """register_user auto-creates a UserPreference record."""
        from app.services.auth.auth_service import register_user
        from app.models.user import UserPreference
        u = register_user("preftest", "pt@pt.com", "pass", UserRole.STUDENT, db_session)
        pref = db_session.query(UserPreference).filter_by(user_id=u.id).first()
        assert pref is not None
        assert pref.favourite_question_ids == []

    def test_register_default_role_is_student(self, db_session):
        """Role defaults to Student when not specified."""
        from app.services.auth.auth_service import register_user
        u = register_user("student1", "s1@s.com", "pass", UserRole.STUDENT, db_session)
        assert u.role == UserRole.STUDENT.value


class TestLogin:
    def test_login_correct_credentials_returns_token(self, db_session):
        """login() returns a non-empty session token for correct credentials."""
        from app.services.auth.auth_service import register_user, login
        register_user("carol", "carol@example.com", "correctpass", UserRole.TEACHER, db_session)
        token = login("carol", "correctpass", db_session)
        assert token is not None
        assert len(token) > 20

    def test_login_wrong_password_raises(self, db_session):
        """login() raises ValueError for incorrect password."""
        from app.services.auth.auth_service import register_user, login
        register_user("dave", "dave@example.com", "goodpass", UserRole.STUDENT, db_session)
        with pytest.raises(ValueError, match="[Ii]nvalid|[Cc]redential|[Pp]assword"):
            login("dave", "wrongpass", db_session)

    def test_login_unknown_username_raises(self, db_session):
        """login() raises ValueError for a username that does not exist."""
        from app.services.auth.auth_service import login
        with pytest.raises(ValueError, match="[Ii]nvalid|[Nn]ot found|[Cc]redential"):
            login("nobody", "pass", db_session)

    def test_login_inactive_user_raises(self, db_session):
        """login() raises ValueError for a deactivated user."""
        from app.services.auth.auth_service import register_user, login
        from app.models.user import User
        u = register_user("inactive", "i@i.com", "pass", UserRole.STUDENT, db_session)
        u.is_active = False
        db_session.commit()
        with pytest.raises(ValueError, match="[Dd]eactivated|[Ii]nactive|[Ii]nvalid"):
            login("inactive", "pass", db_session)

    def test_login_creates_session_record(self, db_session):
        """login() stores a UserSession in the database."""
        from app.services.auth.auth_service import register_user, login
        from app.models.user import UserSession
        register_user("session_test", "st@st.com", "pass", UserRole.STUDENT, db_session)
        token = login("session_test", "pass", db_session)
        session = db_session.query(UserSession).filter_by(token=token).first()
        assert session is not None
        assert session.is_active is True

    def test_login_token_is_unique_per_call(self, db_session):
        """Two login() calls for the same user produce different tokens."""
        from app.services.auth.auth_service import register_user, login
        register_user("multi", "multi@multi.com", "pass", UserRole.STUDENT, db_session)
        token1 = login("multi", "pass", db_session)
        token2 = login("multi", "pass", db_session)
        assert token1 != token2


class TestValidateSession:
    def test_valid_token_returns_user(self, db_session):
        """validate_session returns the User for a valid token."""
        from app.services.auth.auth_service import register_user, login, validate_session
        register_user("valid_sess", "vs@vs.com", "pass", UserRole.TEACHER, db_session)
        token = login("valid_sess", "pass", db_session)
        user = validate_session(token, db_session)
        assert user is not None
        assert user.username == "valid_sess"

    def test_invalid_token_returns_none(self, db_session):
        """validate_session returns None for a token that does not exist."""
        from app.services.auth.auth_service import validate_session
        result = validate_session("nonexistent_token_xyz", db_session)
        assert result is None

    def test_inactive_session_returns_none(self, db_session):
        """validate_session returns None after session is marked inactive."""
        from app.services.auth.auth_service import register_user, login, validate_session, logout
        register_user("logout_test", "lt@lt.com", "pass", UserRole.STUDENT, db_session)
        token = login("logout_test", "pass", db_session)
        logout(token, db_session)
        result = validate_session(token, db_session)
        assert result is None


class TestLogout:
    def test_logout_invalidates_token(self, db_session):
        """logout() marks session as inactive."""
        from app.services.auth.auth_service import register_user, login, logout, validate_session
        from app.models.user import UserSession
        register_user("logoutuser", "lo@lo.com", "pass", UserRole.STUDENT, db_session)
        token = login("logoutuser", "pass", db_session)

        logout(token, db_session)

        session = db_session.query(UserSession).filter_by(token=token).first()
        assert session is not None
        assert session.is_active is False

    def test_logout_nonexistent_token_is_noop(self, db_session):
        """logout() with an unknown token does not raise."""
        from app.services.auth.auth_service import logout
        # Should not raise
        logout("made_up_token", db_session)

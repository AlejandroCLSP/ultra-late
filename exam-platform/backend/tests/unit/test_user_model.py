"""
tests/unit/test_user_model.py — Unit tests for User, UserPreference, StudentProfile ORM models.

Tests:
- User creation with all fields
- Password hashing (bcrypt)
- Role validation (Student, Teacher, ElevatedTeacher, Administrator)
- UserPreference storage of JSON fields
- StudentProfile creation
- is_active defaults
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import UserRole


@pytest.fixture
def db_session():
    """In-memory SQLite session for model tests."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    # Import models so Base sees them
    from app.models import user as _  # noqa: F401
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


class TestUserModel:
    def test_user_creation_basic(self, db_session):
        """User can be created with minimum required fields."""
        from app.models.user import User
        u = User(
            username="testuser",
            email="test@example.com",
            password_hash="$2b$12$hashedpassword",
            role=UserRole.STUDENT.value,
        )
        db_session.add(u)
        db_session.commit()
        db_session.refresh(u)

        assert u.id is not None
        assert u.username == "testuser"
        assert u.email == "test@example.com"
        assert u.role == UserRole.STUDENT.value
        assert u.is_active is True  # default

    def test_user_roles(self, db_session):
        """All user roles can be stored and retrieved."""
        from app.models.user import User
        roles = [UserRole.STUDENT, UserRole.TEACHER, UserRole.ELEVATED_TEACHER, UserRole.ADMINISTRATOR]
        for role in roles:
            u = User(
                username=f"user_{role.value}",
                email=f"{role.value}@example.com",
                password_hash="hash",
                role=role.value,
            )
            db_session.add(u)
        db_session.commit()

        for role in roles:
            found = db_session.query(User).filter_by(role=role.value).first()
            assert found is not None, f"Role {role.value} not stored"
            assert found.role == role.value

    def test_user_is_active_default(self, db_session):
        """User.is_active defaults to True."""
        from app.models.user import User
        u = User(username="active", email="a@a.com", password_hash="hash", role=UserRole.STUDENT.value)
        db_session.add(u)
        db_session.commit()
        db_session.refresh(u)
        assert u.is_active is True

    def test_user_can_be_deactivated(self, db_session):
        """User.is_active can be set to False."""
        from app.models.user import User
        u = User(username="inactive", email="i@i.com", password_hash="hash", role=UserRole.STUDENT.value, is_active=False)
        db_session.add(u)
        db_session.commit()
        db_session.refresh(u)
        assert u.is_active is False

    def test_user_timestamps_auto_set(self, db_session):
        """created_at and updated_at are set automatically."""
        from app.models.user import User
        u = User(username="ts_user", email="ts@ts.com", password_hash="hash", role=UserRole.TEACHER.value)
        db_session.add(u)
        db_session.commit()
        db_session.refresh(u)
        assert u.created_at is not None
        assert u.updated_at is not None

    def test_user_password_hash_stored(self, db_session):
        """password_hash field stores bcrypt hashes."""
        import bcrypt
        from app.models.user import User
        password = "secret123"
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        u = User(username="bcrypt_user", email="b@b.com", password_hash=hashed, role=UserRole.STUDENT.value)
        db_session.add(u)
        db_session.commit()
        db_session.refresh(u)

        assert u.password_hash == hashed
        assert bcrypt.checkpw(password.encode(), u.password_hash.encode())

    def test_user_wrong_password_rejected(self, db_session):
        """bcrypt.checkpw returns False for wrong password."""
        import bcrypt
        from app.models.user import User
        hashed = bcrypt.hashpw(b"correct", bcrypt.gensalt()).decode()
        u = User(username="pw_check", email="pw@pw.com", password_hash=hashed, role=UserRole.STUDENT.value)
        db_session.add(u)
        db_session.commit()
        assert not bcrypt.checkpw(b"wrong", u.password_hash.encode())

    def test_user_unique_username(self, db_session):
        """Duplicate usernames raise IntegrityError."""
        from app.models.user import User
        from sqlalchemy.exc import IntegrityError
        u1 = User(username="dup", email="a@a.com", password_hash="h", role=UserRole.STUDENT.value)
        u2 = User(username="dup", email="b@b.com", password_hash="h", role=UserRole.STUDENT.value)
        db_session.add(u1)
        db_session.commit()
        db_session.add(u2)
        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_user_unique_email(self, db_session):
        """Duplicate emails raise IntegrityError."""
        from app.models.user import User
        from sqlalchemy.exc import IntegrityError
        u1 = User(username="x1", email="same@same.com", password_hash="h", role=UserRole.STUDENT.value)
        u2 = User(username="x2", email="same@same.com", password_hash="h", role=UserRole.STUDENT.value)
        db_session.add(u1)
        db_session.commit()
        db_session.add(u2)
        with pytest.raises(IntegrityError):
            db_session.commit()


class TestUserPreferenceModel:
    def test_preference_creation(self, db_session):
        """UserPreference can be created and linked to a User."""
        from app.models.user import User, UserPreference
        u = User(username="pref_user", email="p@p.com", password_hash="h", role=UserRole.STUDENT.value)
        db_session.add(u)
        db_session.flush()

        pref = UserPreference(
            user_id=u.id,
            favourite_question_ids=[1, 2, 3],
            favourite_resource_ids=[10, 20],
            preferred_boards=["AQA", "OCR"],
            preferred_subjects=["Biology", "Chemistry"],
        )
        db_session.add(pref)
        db_session.commit()
        db_session.refresh(pref)

        assert pref.id is not None
        assert pref.user_id == u.id
        assert pref.favourite_question_ids == [1, 2, 3]
        assert pref.favourite_resource_ids == [10, 20]
        assert pref.preferred_boards == ["AQA", "OCR"]
        assert pref.preferred_subjects == ["Biology", "Chemistry"]

    def test_preference_defaults_to_empty_lists(self, db_session):
        """UserPreference fields default to empty lists."""
        from app.models.user import User, UserPreference
        u = User(username="empty_pref", email="ep@ep.com", password_hash="h", role=UserRole.STUDENT.value)
        db_session.add(u)
        db_session.flush()

        pref = UserPreference(user_id=u.id)
        db_session.add(pref)
        db_session.commit()
        db_session.refresh(pref)

        assert pref.favourite_question_ids == []
        assert pref.favourite_resource_ids == []
        assert pref.preferred_boards == []
        assert pref.preferred_subjects == []

    def test_preference_toggle_favourite(self, db_session):
        """Adding/removing from favourite_question_ids persists correctly."""
        from app.models.user import User, UserPreference
        u = User(username="toggle", email="t@t.com", password_hash="h", role=UserRole.STUDENT.value)
        db_session.add(u)
        db_session.flush()

        pref = UserPreference(user_id=u.id, favourite_question_ids=[1, 2, 3])
        db_session.add(pref)
        db_session.commit()

        # Remove id 2
        ids = list(pref.favourite_question_ids)
        ids.remove(2)
        pref.favourite_question_ids = ids
        db_session.commit()
        db_session.refresh(pref)

        assert 2 not in pref.favourite_question_ids
        assert 1 in pref.favourite_question_ids
        assert 3 in pref.favourite_question_ids

    def test_user_preference_relationship(self, db_session):
        """User.preference relationship resolves to UserPreference."""
        from app.models.user import User, UserPreference
        u = User(username="rel_user", email="r@r.com", password_hash="h", role=UserRole.TEACHER.value)
        db_session.add(u)
        db_session.flush()
        pref = UserPreference(user_id=u.id, preferred_boards=["AQA"])
        db_session.add(pref)
        db_session.commit()
        db_session.refresh(u)

        assert u.preference is not None
        assert u.preference.preferred_boards == ["AQA"]


class TestStudentProfileModel:
    def test_student_profile_creation(self, db_session):
        """StudentProfile can be created linked to a teacher User."""
        from app.models.user import User, StudentProfile
        teacher = User(username="teacher1", email="t1@t.com", password_hash="h", role=UserRole.TEACHER.value)
        db_session.add(teacher)
        db_session.flush()

        profile = StudentProfile(user_id=teacher.id, student_name="Alice Smith")
        db_session.add(profile)
        db_session.commit()
        db_session.refresh(profile)

        assert profile.id is not None
        assert profile.user_id == teacher.id
        assert profile.student_name == "Alice Smith"
        assert profile.created_at is not None

    def test_teacher_multiple_student_profiles(self, db_session):
        """A teacher can have multiple student profiles."""
        from app.models.user import User, StudentProfile
        teacher = User(username="teacher2", email="t2@t.com", password_hash="h", role=UserRole.TEACHER.value)
        db_session.add(teacher)
        db_session.flush()

        for name in ["Bob", "Carol", "Dave"]:
            db_session.add(StudentProfile(user_id=teacher.id, student_name=name))
        db_session.commit()

        profiles = db_session.query(StudentProfile).filter_by(user_id=teacher.id).all()
        assert len(profiles) == 3
        names = {p.student_name for p in profiles}
        assert names == {"Bob", "Carol", "Dave"}

from datetime import datetime, timedelta, timezone
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from auth import _get_jwt_secret, hash_password
from database import Base, get_session
from main import app
from models import Book, Profile


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db


@pytest.fixture
def client(session):
    def override_session():
        yield session

    app.dependency_overrides[get_session] = override_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _register(client: TestClient, email: str, password: str = "Secret1234", full_name: str = "Test User"):
    return client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": full_name, "phone": "01700000000"},
    )


def test_register_login_jwt_and_token_rejection(client: TestClient):
    res = _register(client, "alice@example.com")
    assert res.status_code == 201
    token = res.json()["access_token"]
    assert token

    # Missing token -> 401
    assert client.get("/api/auth/me").status_code == 401
    # Tampered token -> 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401
    # Expired token -> 401
    expired = jwt.encode(
        {
            "sub": "nobody",
            "role": "member",
            "type": "access",
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        _get_jwt_secret(),
        algorithm="HS256",
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401

    # Valid token -> 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Update profile name and phone -> 200 and persisted
    upd = client.put(
        "/api/auth/me",
        json={"full_name": "Alice Updated", "phone": "+8801711111111"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Alice Updated"
    assert upd.json()["phone"] == "+8801711111111"

    me2 = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me2.status_code == 200
    assert me2.json()["full_name"] == "Alice Updated"
    assert me2.json()["phone"] == "+8801711111111"


def test_refresh_rotation_and_logout_revocation(client: TestClient):
    res = _register(client, "bob@example.com")
    assert res.status_code == 201
    token1 = res.json()["access_token"]

    # Refresh rotates cookie and returns new access token
    ref = client.post("/api/auth/refresh")
    assert ref.status_code == 200
    token2 = ref.json()["access_token"]
    assert token2

    # Logout invalidates session immediately
    out = client.post("/api/auth/logout?scope=local", headers={"Authorization": f"Bearer {token2}"})
    assert out.status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token2}"}).status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401


def test_change_password_and_bruteforce_lockout(client: TestClient):
    res = _register(client, "carol@example.com", "Pass12345")
    token = res.json()["access_token"]

    # Wrong current password -> 400
    bad = client.post(
        "/api/auth/change-password",
        json={"current_password": "Wrong1234", "new_password": "NewPass1234"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert bad.status_code == 400

    # Valid password change -> 200
    ok = client.post(
        "/api/auth/change-password",
        json={"current_password": "Pass12345", "new_password": "NewPass1234"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ok.status_code == 200

    # Brute-force lockout after 5 failed logins -> 429
    for _ in range(5):
        r = client.post("/api/auth/login", json={"email": "carol@example.com", "password": "WrongPassword1"})
        assert r.status_code == 401
    locked = client.post("/api/auth/login", json={"email": "carol@example.com", "password": "NewPass1234"})
    assert locked.status_code == 429


def test_rbac_admin_guards_and_ban_enforcement(client: TestClient, session: Session):
    admin1 = Profile(
        auth_user_id="admin-1",
        email="admin1@example.com",
        full_name="Admin One",
        role="admin",
        password_hash=hash_password("Admin1234"),
    )
    admin2 = Profile(
        auth_user_id="admin-2",
        email="admin2@example.com",
        full_name="Admin Two",
        role="admin",
        password_hash=hash_password("Admin1234"),
    )
    member = Profile(
        auth_user_id="member-1",
        email="member1@example.com",
        full_name="Member One",
        role="member",
        password_hash=hash_password("Member1234"),
    )
    session.add_all([admin1, admin2, member])
    session.commit()

    m_tok = client.post("/api/auth/login", json={"email": "member1@example.com", "password": "Member1234"}).json()["access_token"]
    a_tok = client.post("/api/auth/login", json={"email": "admin1@example.com", "password": "Admin1234"}).json()["access_token"]

    # Rule 1: Member cannot access admin endpoints
    assert client.get("/api/admin/stats", headers={"Authorization": f"Bearer {m_tok}"}).status_code == 403

    # Rule 2: Admin cannot change own role or ban another admin
    assert (
        client.patch(
            "/api/admin/users/admin-1/role",
            json={"role": "member"},
            headers={"Authorization": f"Bearer {a_tok}"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/admin/users/admin-2/ban",
            json={"reason": "test"},
            headers={"Authorization": f"Bearer {a_tok}"},
        ).status_code
        == 400
    )

    # Rule 3: Banned user is rejected on the very next request
    ban_res = client.post(
        "/api/admin/users/member-1/ban",
        json={"reason": "Spam"},
        headers={"Authorization": f"Bearer {a_tok}"},
    )
    assert ban_res.status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {m_tok}"}).status_code == 403


def test_group_fine_grained_permissions(client: TestClient, session: Session):
    owner_res = _register(client, "owner@example.com")
    member_res = _register(client, "reader@example.com")
    owner_tok = owner_res.json()["access_token"]
    member_tok = member_res.json()["access_token"]

    book = Book(title="Clean Code", author="Robert Martin", isbn="9780132350884", category="Tech", total_copies=3, available_copies=3)
    session.add(book)
    session.commit()
    session.refresh(book)

    # Owner creates group
    grp = client.post("/api/groups", json={"name": "Tech Club"}, headers={"Authorization": f"Bearer {owner_tok}"}).json()
    gid = grp["id"]

    # Owner adds reader with create=True, update=False, assign=False
    add_m = client.post(
        f"/api/groups/{gid}/members",
        json={"email": "reader@example.com", "can_create": True, "can_update": False, "can_assign": False},
        headers={"Authorization": f"Bearer {owner_tok}"},
    )
    assert add_m.status_code == 201

    # Reader cannot rename group (owner only)
    assert client.patch(f"/api/groups/{gid}", json={"name": "Hijacked"}, headers={"Authorization": f"Bearer {member_tok}"}).status_code == 403

    # Reader CAN add an item (can_create=True)
    item = client.post(f"/api/groups/{gid}/items", json={"book_id": book.id}, headers={"Authorization": f"Bearer {member_tok}"})
    assert item.status_code == 201
    item_id = item.json()["id"]

    # Reader CANNOT update item (can_update=False)
    assert client.patch(f"/api/groups/{gid}/items/{item_id}", json={"status": "reading"}, headers={"Authorization": f"Bearer {member_tok}"}).status_code == 403

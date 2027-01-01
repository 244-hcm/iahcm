import hashlib
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path


class AuthError(ValueError):
    pass


class AuthStore:
    def __init__(
        self,
        database: str | Path = "hcm1.db",
        cookie_days: int = 7,
        owner_email: str = "hcm24pro@outlook.com",
        owner_name: str = "Hèctor Castillón",
        owner_nickname: str = "papá",
    ) -> None:
        self.database = str(database)
        self.cookie_days = cookie_days
        self.owner_email = owner_email.lower()
        self.owner_name = owner_name
        self.owner_nickname = owner_nickname
        self.lock = threading.RLock()
        with sqlite3.connect(self.database) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_tokens (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS api_keys (
                    id TEXT PRIMARY KEY,
                    key_hash TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    prefix TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    revoked_at TEXT,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                )
                """
            )

    @staticmethod
    def _normalize_username(username: str) -> str:
        username = username.strip()
        if not 3 <= len(username) <= 40:
            raise AuthError("El usuario debe tener entre 3 y 40 caracteres")
        if "@" in username:
            if username.count("@") != 1 or "." not in username.rsplit("@", 1)[1]:
                raise AuthError("Introduce un correo electrónico válido")
        elif not all(character.isalnum() or character in "._-" for character in username):
            raise AuthError("El usuario solo puede contener letras, números, puntos, guiones o un correo")
        return username

    @staticmethod
    def _hash_password(password: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            600_000,
        ).hex()

    def is_owner(self, username: str) -> bool:
        return username.lower() == self.owner_email

    def role_for(self, username: str) -> str:
        return "owner" if self.is_owner(username) else "member"

    def register(self, username: str, password: str) -> dict:
        username = self._normalize_username(username)
        if len(password) < 10:
            raise AuthError("La contraseña debe tener al menos 10 caracteres")
        if username.lower() in {
            "admin",
            "owner",
            "root",
            "hcm",
            "hcm1",
            "administrator",
            "administrador",
        }:
            raise AuthError("Ese nombre de usuario esta reservado")

        user_id = secrets.token_urlsafe(18)
        salt = secrets.token_hex(16)
        password_hash = self._hash_password(password, salt)
        with self.lock, sqlite3.connect(self.database) as connection:
            try:
                connection.execute(
                    "INSERT INTO users(id, username, password_hash, password_salt) VALUES (?, ?, ?, ?)",
                    (user_id, username, password_hash, salt),
                )
            except sqlite3.IntegrityError as exc:
                raise AuthError("Ese nombre de usuario ya existe") from exc
        return {
            "id": user_id,
            "username": username,
            "role": self.role_for(username),
            "owner": self.is_owner(username),
        }

    def authenticate(self, username: str, password: str) -> dict:
        username = self._normalize_username(username)
        with self.lock, sqlite3.connect(self.database) as connection:
            row = connection.execute(
                "SELECT id, username, password_hash, password_salt FROM users WHERE lower(username) = lower(?)",
                (username,),
            ).fetchone()
        if row is None:
            raise AuthError("Usuario o contraseña incorrectos")
        user_id, stored_username, password_hash, salt = row
        candidate = self._hash_password(password, salt)
        if not secrets.compare_digest(candidate, password_hash):
            raise AuthError("Usuario o contraseña incorrectos")
        return {
            "id": user_id,
            "username": stored_username,
            "role": self.role_for(stored_username),
            "owner": self.is_owner(stored_username),
        }

    def create_token(self, user_id: str) -> tuple[str, str]:
        token = secrets.token_urlsafe(48)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(days=self.cookie_days)
        expires_text = expires.isoformat()
        with self.lock, sqlite3.connect(self.database) as connection:
            connection.execute(
                "INSERT INTO auth_tokens(token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (token_hash, user_id, expires_text),
            )
        return token, expires_text

    def validate_token(self, token: str) -> dict | None:
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self.lock, sqlite3.connect(self.database) as connection:
            row = connection.execute(
                """
                SELECT u.id, u.username, t.expires_at
                FROM auth_tokens t
                JOIN users u ON u.id = t.user_id
                WHERE t.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
        if row is None:
            return None
        user_id, username, expires_text = row
        if datetime.now(timezone.utc) >= datetime.fromisoformat(expires_text):
            self.revoke_token(token)
            return None
        return {
            "id": user_id,
            "username": username,
            "role": self.role_for(username),
            "owner": self.is_owner(username),
        }

    def revoke_token(self, token: str) -> None:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self.lock, sqlite3.connect(self.database) as connection:
            connection.execute("DELETE FROM auth_tokens WHERE token_hash = ?", (token_hash,))

    def create_api_key(self, user: dict, name: str = "HCM-1") -> dict:
        if not user or not user.get("id"):
            raise AuthError("Inicia sesion para crear una clave API")
        name = name.strip()[:40] or "HCM-1"
        api_key = f"hcm1_{secrets.token_urlsafe(32)}"
        key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
        key_id = secrets.token_urlsafe(12)
        prefix = api_key[:12]
        with self.lock, sqlite3.connect(self.database) as connection:
            connection.execute(
                """
                INSERT INTO api_keys(id, key_hash, name, user_id, prefix)
                VALUES (?, ?, ?, ?, ?)
                """,
                (key_id, key_hash, name, user["id"], prefix),
            )
        return {
            "id": key_id,
            "name": name,
            "prefix": prefix,
            "key": api_key,
        }

    def validate_api_key(self, api_key: str) -> dict | None:
        if not api_key or not api_key.startswith("hcm1_"):
            return None
        key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
        with self.lock, sqlite3.connect(self.database) as connection:
            row = connection.execute(
                """
                SELECT u.id, u.username, k.revoked_at
                FROM api_keys k
                JOIN users u ON u.id = k.user_id
                WHERE k.key_hash = ?
                """,
                (key_hash,),
            ).fetchone()
        if row is None:
            return None
        user_id, username, revoked_at = row
        if revoked_at is not None:
            return None
        return {
            "id": user_id,
            "username": username,
            "role": self.role_for(username),
            "owner": self.is_owner(username),
        }

    def list_api_keys(self, user: dict) -> list[dict]:
        if not user or not user.get("id"):
            raise AuthError("Inicia sesion para listar claves API")
        with self.lock, sqlite3.connect(self.database) as connection:
            rows = connection.execute(
                """
                SELECT id, name, prefix, created_at, revoked_at
                FROM api_keys
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user["id"],),
            ).fetchall()
        return [
            {
                "id": key_id,
                "name": name,
                "prefix": prefix,
                "created_at": created_at,
                "revoked": revoked_at is not None,
            }
            for key_id, name, prefix, created_at, revoked_at in rows
        ]

    def revoke_api_key(self, user: dict, key_id: str) -> bool:
        if not user or not user.get("id"):
            raise AuthError("Inicia sesion para revocar claves API")
        with self.lock, sqlite3.connect(self.database) as connection:
            cursor = connection.execute(
                """
                UPDATE api_keys
                SET revoked_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ? AND revoked_at IS NULL
                """,
                (key_id, user["id"]),
            )
        return cursor.rowcount > 0

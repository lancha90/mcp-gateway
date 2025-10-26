"""
Sistema de autenticación para el panel web del FastMCP Gateway
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

import bcrypt
import jwt
from fastapi import Cookie, HTTPException

logger = logging.getLogger("fastmcp_gateway.auth")


class WebAuthManager:
    """Gestor de autenticación para el panel web"""

    def __init__(self, config: dict):
        """
        Inicializar gestor de autenticación web

        Args:
            config: Configuración de web_admin del config.yaml
        """
        self.config = config
        self.users = {u['username']: u for u in config.get('users', [])}
        self.secret = config['auth']['session_secret']
        self.token_expiry_hours = config['auth'].get('token_expiry_hours', 24)

        logger.info(f"[WebAuthManager:__init__] - Web auth manager initialized [users={len(self.users)}]")

    def verify_password(self, username: str, password: str) -> bool:
        """
        Verificar contraseña de usuario

        Args:
            username: Nombre de usuario
            password: Contraseña en texto plano

        Returns:
            True si la contraseña es correcta
        """
        user = self.users.get(username)
        if not user:
            logger.warning(f"[WebAuthManager:verify_password] - User not found [username={username}]")
            return False

        password_hash = user.get('password_hash', '')
        if not password_hash:
            logger.error(f"[WebAuthManager:verify_password] - No password hash configured [username={username}]")
            return False

        try:
            # Verificar con bcrypt
            result = bcrypt.checkpw(
                password.encode('utf-8'),
                password_hash.encode('utf-8')
            )

            if result:
                logger.info(f"[WebAuthManager:verify_password] - Password verified successfully [username={username}]")
            else:
                logger.warning(f"[WebAuthManager:verify_password] - Invalid password [username={username}]")

            return result

        except Exception as e:
            logger.error(f"[WebAuthManager:verify_password] - Error verifying password [username={username}, error={str(e)}]")
            return False

    def create_session_token(self, username: str) -> str:
        """
        Crear token JWT de sesión

        Args:
            username: Nombre de usuario

        Returns:
            Token JWT codificado
        """
        user = self.users.get(username)
        if not user:
            raise ValueError(f"User not found: {username}")

        # Crear payload del token
        now = datetime.utcnow()
        expiry = now + timedelta(hours=self.token_expiry_hours)

        payload = {
            'username': username,
            'role': user.get('role', 'operator'),
            'email': user.get('email', ''),
            'iat': now,
            'exp': expiry
        }

        # Codificar token
        token = jwt.encode(payload, self.secret, algorithm='HS256')

        logger.info(f"[WebAuthManager:create_session_token] - Session token created [username={username}, expiry={expiry.isoformat()}]")

        return token

    def verify_session_token(self, token: str) -> Optional[dict]:
        """
        Verificar y decodificar token de sesión

        Args:
            token: Token JWT

        Returns:
            Diccionario con datos del usuario si es válido, None si no
        """
        try:
            # Decodificar y verificar token
            payload = jwt.decode(token, self.secret, algorithms=['HS256'])

            username = payload.get('username')
            if not username:
                logger.warning("[WebAuthManager:verify_session_token] - No username in token")
                return None

            # Verificar que el usuario todavía existe
            user = self.users.get(username)
            if not user:
                logger.warning(f"[WebAuthManager:verify_session_token] - User no longer exists [username={username}]")
                return None

            logger.debug(f"[WebAuthManager:verify_session_token] - Token verified successfully [username={username}]")

            return {
                'username': payload['username'],
                'role': payload.get('role', 'operator'),
                'email': payload.get('email', '')
            }

        except jwt.ExpiredSignatureError:
            logger.warning("[WebAuthManager:verify_session_token] - Token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"[WebAuthManager:verify_session_token] - Invalid token [error={str(e)}]")
            return None
        except Exception as e:
            logger.error(f"[WebAuthManager:verify_session_token] - Error verifying token [error={str(e)}]")
            return None

    @staticmethod
    def hash_password(password: str) -> str:
        """
        Generar hash bcrypt de contraseña

        Args:
            password: Contraseña en texto plano

        Returns:
            Hash bcrypt
        """
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
        return hashed.decode('utf-8')

    async def get_current_user(self, session_token: str = Cookie(None)) -> dict:
        """
        Dependency para FastAPI: obtener usuario actual desde cookie

        Args:
            session_token: Token de sesión desde cookie

        Returns:
            Diccionario con datos del usuario

        Raises:
            HTTPException: Si no hay token o es inválido
        """
        if not session_token:
            logger.warning("[WebAuthManager:get_current_user] - No session token provided")
            raise HTTPException(
                status_code=401,
                detail="Not authenticated",
                headers={"WWW-Authenticate": "Bearer"}
            )

        user = self.verify_session_token(session_token)
        if not user:
            logger.warning("[WebAuthManager:get_current_user] - Invalid session token")
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired session",
                headers={"WWW-Authenticate": "Bearer"}
            )

        return user

    def require_admin(self, user: dict):
        """
        Verificar que el usuario tenga rol admin

        Args:
            user: Diccionario con datos del usuario

        Raises:
            HTTPException: Si el usuario no es admin
        """
        if user.get('role') != 'admin':
            logger.warning(f"[WebAuthManager:require_admin] - Insufficient permissions [username={user.get('username')}, role={user.get('role')}]")
            raise HTTPException(
                status_code=403,
                detail="Admin role required"
            )

    def is_admin(self, user: dict) -> bool:
        """
        Verificar si el usuario es admin

        Args:
            user: Diccionario con datos del usuario

        Returns:
            True si es admin
        """
        return user.get('role') == 'admin'

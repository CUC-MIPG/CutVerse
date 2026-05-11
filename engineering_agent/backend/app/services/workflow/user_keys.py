"""
User API Key Utilities

- verify_user_token: Verify JWT token via Supabase Auth and return user_id
- fetch_user_api_keys: Fetch decrypted user API keys via Supabase RPC (service role)
"""

import os
import logging
from typing import Dict, Optional

import requests

logger = logging.getLogger(__name__)


def _strip_env_value(v: str) -> str:
    s = str(v).strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        s = s[1:-1].strip()
    return s


def _get_env_any(names: list[str], default: Optional[str] = None) -> str:
    for n in names:
        v = os.getenv(n)
        if v is not None and str(v).strip():
            return _strip_env_value(v)
    if default is not None:
        return default
    raise RuntimeError(f"Missing required env var (any of): {', '.join(names)}")


def verify_user_token(token: str) -> Optional[str]:
    """
    Verify a Supabase JWT access token and return the user_id.
    Returns None if the token is invalid or expired.
    """
    try:
        supabase_url = _get_env_any(["SUPABASE_URL", "SUPABASE_PROJECT_URL", "SUPABASE_PORJECT_URL"])
        # Try ANON_KEY first, fallback to SERVICE_ROLE_KEY (anon key is legacy)
        try:
            api_key = _get_env_any(["SUPABASE_ANON_KEY", "SUPABASE_API_KEY"])
        except RuntimeError:
            # Fallback to SERVICE_ROLE_KEY if ANON_KEY not found
            api_key = _get_env_any(["SUPABASE_SERVICE_ROLE_KEY"])
            logger.info(f"[UserKeys] Using SERVICE_ROLE_KEY for JWT verification (ANON_KEY not found)")

        resp = requests.get(
            f"{supabase_url}/auth/v1/user",
            headers={
                "Authorization": f"Bearer {token}",
                "apikey": api_key,
            },
            timeout=10,
        )
        if resp.status_code == 200:
            user_data = resp.json()
            user_id = user_data.get("id")
            if user_id:
                logger.info(f"[UserKeys] Token verified, user_id={user_id[:8]}...")
                return user_id
        logger.warning(f"[UserKeys] Token verification failed, status={resp.status_code}")
        return None
    except Exception as e:
        logger.error(f"[UserKeys] Token verification error: {e}")
        return None


def fetch_user_api_keys(user_id: str) -> Dict[str, str]:
    """
    Fetch decrypted API keys for a user via Supabase RPC.
    Uses SERVICE_ROLE_KEY for authorization.
    Returns a dict like {"OPENAI_API_KEY": "sk-...", "ANTHROPIC_API_KEY": "sk-ant-..."}.
    """
    try:
        supabase_url = _get_env_any(["SUPABASE_URL", "SUPABASE_PROJECT_URL", "SUPABASE_PORJECT_URL"])
        service_role_key = _get_env_any(["SUPABASE_SERVICE_ROLE_KEY"])

        resp = requests.post(
            f"{supabase_url}/rest/v1/rpc/get_user_api_keys_decrypted",
            json={"p_user_id": user_id},
            headers={
                "Authorization": f"Bearer {service_role_key}",
                "apikey": service_role_key,
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                logger.info(f"[UserKeys] Fetched user keys: {list(data.keys())}")
                return data
        logger.warning(f"[UserKeys] Failed to fetch user keys, status={resp.status_code}")
        return {}
    except Exception as e:
        logger.error(f"[UserKeys] Error fetching user keys: {e}")
        return {}

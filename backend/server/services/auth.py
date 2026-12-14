"""Face-authentication helpers exposed by the API.

The original app ran this flow before showing the main UI.  In the web build the
flow is optional: hosted Linux servers usually have no camera, and the frontend
falls back to a manual launch button.
"""

from __future__ import annotations

import functools
import logging
import os
import sys

from backend.Engine.paths import get_app_data_dir, get_resource_path

logger = logging.getLogger(__name__)

AUTH_USERNAME = os.environ.get("VISIONQUEST_AUTH_USERNAME", "owner")
MAX_AUTH_ATTEMPTS = int(os.environ.get("VISIONQUEST_AUTH_MAX_ATTEMPTS", "3"))
RETRY_DELAY_SECONDS = float(os.environ.get("VISIONQUEST_AUTH_RETRY_DELAY", "2"))


def _authentication_database_path() -> str:
    """Keep the dev database, but use app data once packaged."""
    if getattr(sys, "frozen", False):
        return os.path.join(
            get_app_data_dir(),
            "security",
            "database",
            "authentication.db",
        )

    return get_resource_path(
        "backend",
        "settings",
        "security",
        "database",
        "authentication.db",
    )


@functools.lru_cache(maxsize=1)
def _probe_dependencies() -> tuple[bool, str]:
    flag = os.environ.get("VISIONQUEST_FACE_AUTH", "").strip().lower()
    if flag in {"0", "false", "off", "no"}:
        return False, "Face authentication disabled by VISIONQUEST_FACE_AUTH."

    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
    except Exception as exc:
        return False, f"OpenCV/numpy is unavailable: {exc}"

    try:
        from backend.settings.security.authentication import AuthenticationSystem  # noqa: F401
    except Exception as exc:
        return False, f"Authentication module could not be loaded: {exc}"

    return True, ""


def face_auth_status() -> dict:
    available, error = _probe_dependencies()
    registered = False
    if available:
        try:
            from backend.settings.security.authentication import AuthenticationSystem

            authenticator = AuthenticationSystem(
                database_path=_authentication_database_path()
            )
            try:
                registered = bool(
                    authenticator.has_registered_face(AUTH_USERNAME)
                )
            finally:
                authenticator.close()
        except Exception as exc:
            logger.exception("Could not inspect face registration")
            available = False
            error = str(exc)

    return {
        "available": available,
        "registered": registered,
        "username": AUTH_USERNAME,
        "platform": sys.platform,
        "error": error,
    }


def run_face_authentication() -> dict:
    status = face_auth_status()
    if not status["available"]:
        return {
            "authenticated": False,
            "available": False,
            "registrationAttempted": False,
            "message": (
                "Face authentication is not available on this host. "
                "Launch the assistant manually to continue."
            ),
            "attempts": 0,
        }

    from backend.settings.security.authentication import AuthenticationSystem

    authenticator = AuthenticationSystem(
        database_path=_authentication_database_path()
    )

    try:
        registered = authenticator.has_registered_face(AUTH_USERNAME)

        if not registered:
            print("No registered face found. Starting registration...")
            result = authenticator.register_face(AUTH_USERNAME)
            return {
                "authenticated": bool(result),
                "available": True,
                "registrationAttempted": True,
                "message": (
                    "Face registered. Welcome to Wanda."
                    if result
                    else "Face registration failed or was cancelled."
                ),
                "attempts": 0,
            }

        attempts = 0
        while attempts < max(1, MAX_AUTH_ATTEMPTS):
            attempts += 1
            if authenticator.authenticate(AUTH_USERNAME):
                return {
                    "authenticated": True,
                    "available": True,
                    "registrationAttempted": False,
                    "message": "Authenticated.",
                    "attempts": attempts,
                }
            if attempts < MAX_AUTH_ATTEMPTS:
                import time

                time.sleep(RETRY_DELAY_SECONDS)

        return {
            "authenticated": False,
            "available": True,
            "registrationAttempted": False,
            "message": (
                f"Access denied. All {MAX_AUTH_ATTEMPTS} attempts failed."
            ),
            "attempts": attempts,
        }
    except Exception as exc:
        logger.exception("Face authentication failed")
        return {
            "authenticated": False,
            "available": True,
            "registrationAttempted": False,
            "message": f"Face authentication error: {exc}",
            "attempts": 0,
        }
    finally:
        authenticator.close()

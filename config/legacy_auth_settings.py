"""Temporary settings for bridging databases created before the BLOODLOOP user model.

Use only for the one-time `accounts.0001_initial` bootstrap described in the
Windows startup script. Normal development and all ongoing migrations use
`config.settings` with `accounts.User` as AUTH_USER_MODEL.
"""

from .settings import *  # noqa: F401,F403

AUTH_USER_MODEL = "auth.User"

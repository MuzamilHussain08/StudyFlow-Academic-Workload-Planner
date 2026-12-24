"""Application errors.

The user interface shows ``str(error)``, so messages are written for students
and never mention another user's data (NFR-08).
"""


class AppError(Exception):
    """Base class for every expected, user-facing error."""


class ValidationError(AppError):
    """Input failed validation (NFR-04)."""


class DuplicateError(AppError):
    """An email address or course code is already in use."""


class AuthenticationError(AppError):
    """The login failed or the token is not acceptable."""


class TokenError(AuthenticationError):
    """Base class for JWT problems (FR-09)."""


class MissingTokenError(TokenError):
    """No token was supplied."""


class MalformedTokenError(TokenError):
    """The value is not a well-formed JWT."""


class ExpiredTokenError(TokenError):
    """The token is older than its ``exp`` claim."""


class InvalidTokenError(TokenError):
    """Wrong signature, wrong claims, or the user no longer exists."""


class PermissionDeniedError(AppError):
    """The user is known, but the role does not include this action."""


class NotFoundError(AppError):
    """The record does not exist *for this user*.

    The same error is raised for another user's record, so the response never
    reveals that the record exists.
    """


class DependencyError(AppError):
    """A prerequisite rule was broken (self, circular, or incomplete)."""

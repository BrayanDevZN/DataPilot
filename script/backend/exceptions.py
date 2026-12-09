"""Custom exceptions of the project."""


class EnvNotFoundError(Exception):
    """Raised when one or more required environment variables are missing."""

    def __init__(self, names: list[str]) -> None:
        self.names = names
        super().__init__(f"Environment variable(s) not found: {', '.join(names)}")


class DatabaseConnectionError(Exception):
    """Raised when the database does not answer after every connection attempt."""

    def __init__(self, attempts: int) -> None:
        self.attempts = attempts
        super().__init__(f"Could not connect to the database after {attempts} attempts")


class DatabaseOperationError(Exception):
    """Raised when a database operation fails; the original error is the cause."""

    def __init__(self, operation: str) -> None:
        self.operation = operation
        super().__init__(f"Database operation failed: {operation}")


class DatabaseMigrationError(Exception):
    """Raised when creating or dropping the tables fails; the original error is the cause."""

    def __init__(self, action: str) -> None:
        self.action = action
        super().__init__(f"Database migration failed: {action}")


class CacheOperationError(Exception):
    """Raised when a cache operation fails; the original error, if any, is the cause."""

    def __init__(self, operation: str) -> None:
        self.operation = operation
        super().__init__(f"Cache operation failed: {operation}")


class CacheConnectionError(Exception):
    """Raised when the cache does not answer after every connection attempt."""

    def __init__(self, attempts: int) -> None:
        self.attempts = attempts
        super().__init__(f"Could not connect to the cache after {attempts} attempts")


class HashError(Exception):
    """Raised when a password cannot be hashed or checked; the original error is the cause."""

    def __init__(self, action: str, reason: str) -> None:
        self.action = action
        self.reason = reason
        super().__init__(f"Could not {action} the password: {reason}")


class TokenError(Exception):
    """Base error for tokens that cannot be created or read."""


class TokenExpiredError(TokenError):
    """Raised when a token is valid but its time is over."""

    def __init__(self) -> None:
        super().__init__("Token expired")


class TokenInvalidError(TokenError):
    """Raised when a token is malformed, tampered with, or signed with another key."""

    def __init__(self, reason: str = "Invalid token") -> None:
        self.reason = reason
        super().__init__(reason)


class DataToolError(Exception):
    """Raised when a data tool cannot run a plan; the original error is the cause."""

    def __init__(self, operation: str, reason: str) -> None:
        self.operation = operation
        self.reason = reason
        super().__init__(f"Data tool '{operation}' failed: {reason}")


class ResponseError(Exception):
    """Raised when the model cannot be set up or does not answer; the original error is the cause."""

    def __init__(self, action: str, reason: str) -> None:
        self.action = action
        self.reason = reason
        super().__init__(f"Could not {action}: {reason}")


class SenderError(Exception):
    """Raised when the sender cannot be set up or an email cannot be sent; the original error is the cause."""

    def __init__(self, action: str, reason: str) -> None:
        self.action = action
        self.reason = reason
        super().__init__(f"Could not {action}: {reason}")


class IngestionError(Exception):
    """Raised when an uploaded dataset cannot be read; the message is safe to show to the user."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class GoogleAuthError(Exception):
    """Raised when a Google sign-in is refused (bad token, wrong app, unverified email); the message is safe to show."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class GoogleUnavailableError(Exception):
    """Raised when Google cannot be reached or Google sign-in is not set up; the message is safe to show."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)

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

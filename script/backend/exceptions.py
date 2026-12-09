"""Custom exceptions of the project."""


class EnvNotFoundError(Exception):
    """Raised when one or more required environment variables are missing."""

    def __init__(self, names: list[str]) -> None:
        self.names = names
        super().__init__(f"Environment variable(s) not found: {', '.join(names)}")

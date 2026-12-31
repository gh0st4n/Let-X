"""Error types and process exit codes shared by Let-X commands."""

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_BACKEND = 3


class LetxError(Exception):
    """Base error that carries a process exit code."""

    exit_code = EXIT_ERROR

    def __init__(self, message: str, *, exit_code: int | None = None):
        self.message = message
        if exit_code is not None:
            self.exit_code = exit_code
        super().__init__(message)


class CommandError(LetxError):
    """Runtime failure while running a Let-X command."""

    exit_code = EXIT_ERROR


class UsageError(LetxError):
    """Invalid command-line usage or argument value."""

    exit_code = EXIT_USAGE


class BackendError(LetxError):
    """The xbps-src backend is unavailable or cannot be started."""

    exit_code = EXIT_BACKEND


class NetworkError(CommandError):
    """A repository network request failed after bounded retries."""


class HttpStatusError(NetworkError):
    """A repository request returned an HTTP error status."""

    def __init__(self, url: str, status: int, reason: str):
        self.url = url
        self.status = status
        self.reason = reason
        super().__init__(
            f"Failed to retrieve data from {url}: HTTP {status} {reason}"
        )

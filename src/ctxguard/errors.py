class CtxGuardError(Exception):
    """Base class for expected CtxGuard failures."""


class WorkspaceBoundaryError(CtxGuardError):
    """A requested path is outside the configured workspace."""


class GitExecutionError(CtxGuardError):
    """A Git command failed or exceeded its time limit."""


class NetworkLookupError(CtxGuardError):
    """A registry lookup failed safely."""


class ConfigurationError(CtxGuardError):
    """A configuration file is invalid."""

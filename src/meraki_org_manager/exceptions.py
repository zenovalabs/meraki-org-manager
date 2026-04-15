class MerakiOrgManagerError(Exception):
    """Base exception for the application."""


class ConfigurationError(MerakiOrgManagerError):
    """Raised when the local deployment configuration is invalid."""


class DeploymentConflictError(MerakiOrgManagerError):
    """Raised when the desired deployment conflicts with existing resources."""


class MissingCredentialError(MerakiOrgManagerError):
    """Raised when credentials required for deploy are missing."""

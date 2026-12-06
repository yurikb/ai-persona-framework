"""Exception hierarchy for the framework."""


class FrameworkError(Exception):
    """Base error for all framework failures."""


class ProviderError(FrameworkError):
    """A provider failed for a transient reason."""


class AllProvidersFailedError(FrameworkError):
    """Every configured provider failed."""


class ModelOutputError(FrameworkError):
    """The model returned output that failed validation."""


class ToolError(FrameworkError):
    """A tool rejected its input or failed during execution."""


class PersistenceError(FrameworkError):
    """A persistence operation failed."""


class SafetyRejected(FrameworkError):
    """The safety gate denied the action."""


class ApprovalRequired(FrameworkError):
    """The action requires explicit human approval before proceeding."""


class InvalidTransition(FrameworkError):
    """An invalid task state transition was attempted."""


class KillSwitchActive(FrameworkError):
    """The kill switch is active; processing aborted."""
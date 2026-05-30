class CNCPlatformError(Exception):
    """Base exception for the platform."""
    pass


class FileValidationError(CNCPlatformError):
    """Raised when an uploaded file is invalid."""
    pass


class UnsupportedFileTypeError(FileValidationError):
    """Raised when the file type is not supported."""
    pass


class FileTooLargeError(FileValidationError):
    """Raised when the file exceeds the size limit."""
    pass


class CADParsingError(CNCPlatformError):
    """Raised when a STEP/CAD file cannot be parsed."""
    pass


class FeasibilityError(CNCPlatformError):
    """Raised during feasibility analysis."""
    pass


class RFQNotFoundError(CNCPlatformError):
    """Raised when an RFQ record is not found."""
    pass


class CompanyProfileNotFoundError(CNCPlatformError):
    """Raised when a company capability profile is not found."""
    pass

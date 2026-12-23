

class FinSwarmError(Exception):
    """Base exception for FinSwarm agents."""


class DatabaseError(FinSwarmError):
    """Database error for FinSwarm PostgreSQL operations"""
    pass

class TransactionNotFoundError(FinSwarmError):
    """Raised when a transaction is not found in the database"""
    pass
class GNNServiceError(FinSwarmError): 
    """Raised when agent failed to use GNNService"""
    pass
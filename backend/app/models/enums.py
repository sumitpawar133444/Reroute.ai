from enum import Enum


class Priority(str, Enum):
    STANDARD = "STANDARD"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SlaTier(str, Enum):
    BRONZE = "BRONZE"
    SILVER = "SILVER"
    GOLD = "GOLD"


class TransportMode(str, Enum):
    AIR = "AIR"
    SEA = "SEA"
    RAIL = "RAIL"
    ROAD = "ROAD"


class EventType(str, Enum):
    PORT_CLOSURE = "PORT_CLOSURE"
    WEATHER_ANOMALY = "WEATHER_ANOMALY"
    CARRIER_DELAY = "CARRIER_DELAY"
    SUPPLIER_OUTAGE = "SUPPLIER_OUTAGE"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    AT_RISK = "AT_RISK"
    CANCELLED = "CANCELLED"


class ShipmentStatus(str, Enum):
    PLANNED = "PLANNED"
    IN_TRANSIT = "IN_TRANSIT"
    DELAYED = "DELAYED"
    REROUTED = "REROUTED"
    DELIVERED = "DELIVERED"
    BLOCKED = "BLOCKED"


class CarrierStatus(str, Enum):
    ACTIVE = "ACTIVE"
    DELAYED = "DELAYED"
    INACTIVE = "INACTIVE"


class DisruptionStatus(str, Enum):
    OPEN = "OPEN"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    CLOSED = "CLOSED"
    DUPLICATE = "DUPLICATE"


class IncidentStatus(str, Enum):
    OPEN = "OPEN"
    PROCESSING = "PROCESSING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXECUTED = "EXECUTED"
    ESCALATED = "ESCALATED"
    FAILED = "FAILED"


class ApprovalStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ExecutionStatus(str, Enum):
    PENDING = "PENDING"
    BLOCKED = "BLOCKED"
    EXECUTED = "EXECUTED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class ActorType(str, Enum):
    SYSTEM = "SYSTEM"
    AGENT = "AGENT"
    COORDINATOR = "COORDINATOR"
    TOOL = "TOOL"


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    COORDINATOR = "COORDINATOR"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"


class ConnectorStatus(str, Enum):
    SANDBOX = "SANDBOX"
    CONNECTED = "CONNECTED"
    ERROR = "ERROR"
    DISCONNECTED = "DISCONNECTED"

"""Data models mirroring the MobiDesk Android R2 client contracts."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class VmLifecycle(str, Enum):
    STOPPED = "STOPPED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"

    @property
    def is_known_negative(self) -> bool:
        return self in (
            VmLifecycle.STOPPED,
            VmLifecycle.STARTING,
            VmLifecycle.STOPPING,
            VmLifecycle.ERROR,
        )

    @classmethod
    def parse(cls, value: Optional[str]) -> "VmLifecycle":
        if not value:
            return cls.UNKNOWN
        try:
            return cls(value.strip().upper())
        except ValueError:
            return cls.UNKNOWN


class RdpTransport(str, Enum):
    NOT_CHECKED = "NOT_CHECKED"
    TCP_UNREACHABLE = "TCP_UNREACHABLE"
    TCP_REACHABLE = "TCP_REACHABLE"
    RDP_NEGOTIATION_OK = "RDP_NEGOTIATION_OK"
    UNKNOWN = "UNKNOWN"

    @property
    def is_known_negative(self) -> bool:
        return self in (RdpTransport.TCP_UNREACHABLE, RdpTransport.TCP_REACHABLE)

    @classmethod
    def parse(cls, value: Optional[str]) -> "RdpTransport":
        if not value:
            return cls.UNKNOWN
        try:
            return cls(value.strip().upper())
        except ValueError:
            return cls.UNKNOWN


class WorkspaceStateKind(str, Enum):
    ACCOUNT_NOT_PROVISIONED = "ACCOUNT_NOT_PROVISIONED"
    NO_ASSIGNMENT = "NO_ASSIGNMENT"
    POOL_BUSY = "POOL_BUSY"
    ASSIGNMENT_INVALID = "ASSIGNMENT_INVALID"
    ASSIGNED = "ASSIGNED"


@dataclass(frozen=True)
class AuthSession:
    access_token: str
    refresh_token: Optional[str]
    user_id: str
    email: str


@dataclass(frozen=True)
class StudentProfile:
    id: str
    name: str
    college: str


@dataclass(frozen=True)
class VmSummary:
    id: str
    name: str
    hostname: Optional[str] = None
    lan_url: Optional[str] = None
    broker_port: Optional[int] = None
    status: Optional[str] = None


@dataclass(frozen=True)
class AssignedWorkspace:
    display_label: str
    assignment_tag: str
    vm_id: str
    hostname: Optional[str] = None
    lan_url: Optional[str] = None
    broker_port: Optional[int] = None


@dataclass(frozen=True)
class WorkspaceResult:
    kind: WorkspaceStateKind
    profile: Optional[StudentProfile] = None
    assigned: Optional[AssignedWorkspace] = None
    reason: Optional[str] = None


@dataclass(frozen=True)
class VmStatusSample:
    lifecycle: VmLifecycle
    rdp_transport: RdpTransport
    assignment_tag: str
    stale_after_seconds: int = 15
    sampled_at: Optional[str] = None
    request_id: Optional[str] = None
    request_started_mono: float = field(default_factory=time.monotonic)
    response_received_mono: float = field(default_factory=time.monotonic)

    def age_upper_bound_seconds(self, now_mono: Optional[float] = None) -> float:
        now = time.monotonic() if now_mono is None else now_mono
        rtt = max(0.0, self.response_received_mono - self.request_started_mono)
        elapsed = max(0.0, now - self.response_received_mono)
        return rtt + elapsed

    def is_fresh(self, now_mono: Optional[float] = None) -> bool:
        if self.response_received_mono < self.request_started_mono:
            return False
        return self.age_upper_bound_seconds(now_mono) < float(self.stale_after_seconds)

    def relative_age_text(self, now_mono: Optional[float] = None) -> str:
        age = int(self.age_upper_bound_seconds(now_mono))
        if age < 5:
            return "Updated just now"
        if age < self.stale_after_seconds:
            return f"Updated {age} seconds ago"
        return "Status needs refreshing"

    @property
    def is_online(self) -> bool:
        return (
            self.lifecycle == VmLifecycle.RUNNING
            and self.rdp_transport == RdpTransport.RDP_NEGOTIATION_OK
        )

    @property
    def is_pending(self) -> bool:
        return (
            self.lifecycle == VmLifecycle.STARTING
            or self.rdp_transport == RdpTransport.TCP_REACHABLE
        )


@dataclass(frozen=True)
class RdpCertificatePin:
    mode: str = "LEAF_X509_DER_SHA256"
    fingerprint_sha256: str = ""


@dataclass(frozen=True)
class SessionGrant:
    grant: str
    expires_at: str
    relay_path: str
    rdp_certificate: RdpCertificatePin
    request_id: Optional[str] = None
    received_at_mono: float = field(default_factory=time.monotonic)
    max_duration_seconds: int = 60

    def is_expired(self, now_mono: Optional[float] = None) -> bool:
        now = time.monotonic() if now_mono is None else now_mono
        return max(0.0, now - self.received_at_mono) > float(self.max_duration_seconds)


@dataclass(frozen=True)
class ResolvedBrokerEndpoint:
    base_url: str
    is_lan_direct: bool

    @property
    def transport_label(self) -> str:
        return "LAN Direct" if self.is_lan_direct else "Cloudflare Tunnel"


class ApiError(Exception):
    """Structured error raised by Supabase or Broker API calls."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        is_auth_expired: bool = False,
        is_rate_limited: bool = False,
        retry_after_seconds: int = 0,
        is_network_error: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.is_auth_expired = is_auth_expired
        self.is_rate_limited = is_rate_limited
        self.retry_after_seconds = retry_after_seconds
        self.is_network_error = is_network_error


def get_lifecycle_copy(lifecycle: Optional[VmLifecycle]) -> tuple[str, str]:
    mapping = {
        VmLifecycle.STOPPED: (
            "Powered off",
            "Your Cloud PC is powered off. Contact the lab administrator.",
        ),
        VmLifecycle.STARTING: (
            "Starting",
            "Your Cloud PC is starting or is not ready yet.",
        ),
        VmLifecycle.RUNNING: (
            "Powered on",
            "Power is on. Remote Desktop readiness is shown separately.",
        ),
        VmLifecycle.STOPPING: (
            "Shutting down",
            "Your Cloud PC is shutting down. Try again when it is ready.",
        ),
        VmLifecycle.ERROR: (
            "Needs attention",
            "Your Cloud PC needs attention. Contact the lab administrator.",
        ),
    }
    if lifecycle in mapping:
        return mapping[lifecycle]
    return (
        "Power status unavailable",
        "We could not confirm your Cloud PC power state. Refresh status to try again.",
    )


def get_transport_copy(transport: Optional[RdpTransport]) -> tuple[str, str]:
    mapping = {
        RdpTransport.NOT_CHECKED: (
            "Not checked yet",
            "The remote desktop connection has not been checked yet.",
        ),
        RdpTransport.TCP_UNREACHABLE: (
            "Cannot reach remote desktop service",
            "Your Cloud PC cannot be reached right now.",
        ),
        RdpTransport.TCP_REACHABLE: (
            "Service responding",
            "The service responded, but RDP negotiation is not ready.",
        ),
        RdpTransport.RDP_NEGOTIATION_OK: (
            "Ready for Windows sign-in",
            "RDP negotiation succeeded. Your Windows credentials are still required.",
        ),
    }
    if transport in mapping:
        return mapping[transport]
    return (
        "Connection status unavailable",
        "We could not verify the remote desktop service. Refresh status to try again.",
    )

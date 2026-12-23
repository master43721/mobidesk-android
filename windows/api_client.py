"""Supabase Auth/RPC & Broker HTTP client matching the MobiDesk Android R2 protocol."""

from __future__ import annotations

import time
from typing import Any, Optional

import requests

from config import HTTP_TIMEOUT_SECONDS
from models import (
    ApiError,
    AssignedWorkspace,
    AuthSession,
    RdpCertificatePin,
    RdpTransport,
    SessionGrant,
    StudentProfile,
    VmLifecycle,
    VmStatusSample,
    VmSummary,
    WorkspaceResult,
    WorkspaceStateKind,
)


def _safe_auth_error_message(resp: requests.Response) -> str:
    try:
        data = resp.json()
        raw = " ".join(
            str(data.get(k, "") or "")
            for k in ("error_code", "error", "error_description", "msg", "message")
        ).lower()
    except Exception:
        raw = (resp.text or "").lower()

    if "invalid_credentials" in raw or "invalid login credentials" in raw or "invalid password" in raw:
        return "Invalid login credentials."
    if "email_not_confirmed" in raw or "email not confirmed" in raw:
        return "Confirm your school email before signing in."
    if "over_request_rate_limit" in raw or "rate limit" in raw or resp.status_code == 429:
        return "Too many sign-in requests have been made. Please wait before retrying."
    if resp.status_code in (400, 401):
        return "Invalid login credentials."
    return "We couldn't reach the sign-in service. Check your connection and try again."


def _parse_retry_after(resp: requests.Response, default: int = 10) -> int:
    header = resp.headers.get("Retry-After", "").strip()
    if header.isdigit():
        return max(1, int(header))
    try:
        body = resp.json()
        val = body.get("retryAfterSeconds")
        if val is not None and int(val) > 0:
            return int(val)
    except Exception:
        pass
    return default


def _parse_error_message(resp: requests.Response, fallback: str) -> str:
    try:
        data = resp.json()
        msg = data.get("message")
        if isinstance(msg, str) and msg.strip():
            return msg.strip()
    except Exception:
        pass
    return fallback


class MobiDeskApiClient:
    def __init__(
        self,
        supabase_url: str,
        supabase_anon_key: str,
        *,
        timeout_seconds: float = HTTP_TIMEOUT_SECONDS,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.supabase_url = supabase_url.strip().rstrip("/")
        self.supabase_anon_key = supabase_anon_key.strip()
        self.timeout_seconds = timeout_seconds
        self._http = session or requests.Session()

    def _supabase_headers(self, access_token: Optional[str] = None, *, json_body: bool = False) -> dict[str, str]:
        headers = {
            "apikey": self.supabase_anon_key,
            "Accept": "application/json",
        }
        if json_body:
            headers["Content-Type"] = "application/json"
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        return headers

    def sign_in(self, email: str, password: str) -> AuthSession:
        url = f"{self.supabase_url}/auth/v1/token?grant_type=password"
        try:
            resp = self._http.post(
                url,
                headers=self._supabase_headers(json_body=True),
                json={"email": email.strip(), "password": password},
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise ApiError("No internet connection available.", is_network_error=True) from exc

        if resp.status_code != 200:
            raise ApiError(
                _safe_auth_error_message(resp),
                status_code=resp.status_code,
                is_rate_limited=resp.status_code == 429,
            )

        data = resp.json()
        access_token = str(data.get("access_token") or "").strip()
        user = data.get("user") or {}
        user_id = str(user.get("id") or "").strip()
        user_email = str(user.get("email") or email.strip()).strip()
        if not access_token or not user_id:
            raise ApiError("We couldn't verify this account. Sign in again.", status_code=resp.status_code)

        return AuthSession(
            access_token=access_token,
            refresh_token=data.get("refresh_token"),
            user_id=user_id,
            email=user_email,
        )

    def sign_out(self, access_token: str) -> None:
        if not access_token:
            return
        url = f"{self.supabase_url}/auth/v1/logout?scope=local"
        try:
            self._http.post(
                url,
                headers=self._supabase_headers(access_token),
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise ApiError(
                "Could not confirm sign-out with the service.",
                is_network_error=True,
            ) from exc

    def fetch_student_profile(self, access_token: str, user_id: str) -> Optional[StudentProfile]:
        url = f"{self.supabase_url}/rest/v1/students"
        try:
            resp = self._http.get(
                url,
                headers=self._supabase_headers(access_token),
                params={"select": "id,name,college", "id": f"eq.{user_id}"},
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise ApiError(
                "We couldn't reach the sign-in service. Check your connection and try again.",
                is_network_error=True,
            ) from exc

        if resp.status_code in (401, 403):
            raise ApiError(
                "Your sign-in session expired. Sign in again.",
                status_code=resp.status_code,
                is_auth_expired=True,
            )
        if resp.status_code != 200:
            raise ApiError(
                "We couldn't load your student profile. Please try again.",
                status_code=resp.status_code,
            )

        rows = resp.json()
        if not isinstance(rows, list) or not rows:
            return None
        row = rows[0]
        return StudentProfile(
            id=str(row.get("id") or ""),
            name=str(row.get("name") or ""),
            college=str(row.get("college") or ""),
        )

    def claim_vm(self, access_token: str) -> list[VmSummary]:
        url = f"{self.supabase_url}/rest/v1/rpc/claim_vm"
        try:
            resp = self._http.post(
                url,
                headers=self._supabase_headers(access_token, json_body=True),
                json={},
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise ApiError(
                "We couldn't reach the lab pool service. Check your connection and try again.",
                is_network_error=True,
            ) from exc

        if resp.status_code in (401, 403):
            raise ApiError(
                "Your sign-in session expired. Sign in again.",
                status_code=resp.status_code,
                is_auth_expired=True,
            )
        if resp.status_code != 200:
            raise ApiError(
                _parse_error_message(resp, "We couldn't claim a lab VM. Please try again."),
                status_code=resp.status_code,
            )

        payload = resp.json()
        if not isinstance(payload, list):
            return []
        result: list[VmSummary] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            broker_port = item.get("broker_port")
            result.append(
                VmSummary(
                    id=str(item.get("id") or ""),
                    name=str(item.get("name") or ""),
                    hostname=item.get("hostname"),
                    lan_url=item.get("lan_url"),
                    broker_port=int(broker_port) if broker_port is not None else None,
                    status=item.get("status"),
                )
            )
        return result

    def load_workspace(self, access_token: str, user_id: str) -> WorkspaceResult:
        if not user_id.strip():
            return WorkspaceResult(kind=WorkspaceStateKind.ACCOUNT_NOT_PROVISIONED)

        profile = self.fetch_student_profile(access_token, user_id)
        if profile is None:
            return WorkspaceResult(kind=WorkspaceStateKind.ACCOUNT_NOT_PROVISIONED)

        claimed = self.claim_vm(access_token)
        if not claimed:
            return WorkspaceResult(kind=WorkspaceStateKind.POOL_BUSY, profile=profile)

        if len(claimed) > 1:
            return WorkspaceResult(
                kind=WorkspaceStateKind.ASSIGNMENT_INVALID,
                profile=profile,
                reason="Multiple assignments detected",
            )

        vm = claimed[0]
        if not vm.id.strip() or not vm.name.strip():
            return WorkspaceResult(
                kind=WorkspaceStateKind.ASSIGNMENT_INVALID,
                profile=profile,
                reason="Corrupt assignment data: VM identifier or name is blank",
            )

        return WorkspaceResult(
            kind=WorkspaceStateKind.ASSIGNED,
            profile=profile,
            assigned=AssignedWorkspace(
                display_label=vm.name,
                assignment_tag=f"asg_tag_{vm.id}",
                vm_id=vm.id,
                hostname=vm.hostname,
                lan_url=vm.lan_url,
                broker_port=vm.broker_port,
            ),
        )

    def heartbeat_vm(self, access_token: str, vm_id: str) -> bool:
        if not vm_id or not access_token:
            return False
        url = f"{self.supabase_url}/rest/v1/rpc/heartbeat_vm"
        try:
            resp = self._http.post(
                url,
                headers=self._supabase_headers(access_token, json_body=True),
                json={"p_vm_id": vm_id},
                timeout=self.timeout_seconds,
            )
            if resp.status_code == 200:
                val = resp.json()
                return bool(val) if isinstance(val, bool) else True
            return False
        except Exception:
            return False

    def release_vm(self, access_token: str, vm_id: str) -> bool:
        if not vm_id or not access_token:
            return False
        url = f"{self.supabase_url}/rest/v1/rpc/release_vm"
        try:
            resp = self._http.post(
                url,
                headers=self._supabase_headers(access_token, json_body=True),
                json={"p_vm_id": vm_id},
                timeout=self.timeout_seconds,
            )
            if resp.status_code == 200:
                val = resp.json()
                return bool(val) if isinstance(val, bool) else True
            return False
        except Exception:
            return False

    def get_vm_status(self, broker_base_url: str, access_token: str) -> VmStatusSample:
        if not access_token:
            raise ApiError("Your sign-in session expired. Sign in again.", is_auth_expired=True)

        url = f"{broker_base_url.strip().rstrip('/')}/v1/vm-status"
        start_mono = time.monotonic()
        try:
            resp = self._http.get(
                url,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json",
                },
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise ApiError(
                "We could not verify your assigned Cloud PC. Try again.",
                is_network_error=True,
            ) from exc
        end_mono = time.monotonic()

        if resp.status_code == 200:
            try:
                data: dict[str, Any] = resp.json()
            except Exception as exc:
                raise ApiError("We could not verify your assigned Cloud PC. Try again.") from exc
            tag = str(data.get("assignmentTag") or "").strip()
            if not tag:
                raise ApiError("We could not verify your assigned Cloud PC. Try again.")
            stale_after = int(data.get("staleAfterSeconds") or 15)
            if stale_after <= 0:
                stale_after = 15
            return VmStatusSample(
                lifecycle=VmLifecycle.parse(data.get("lifecycle")),
                rdp_transport=RdpTransport.parse(data.get("rdpTransport")),
                assignment_tag=tag,
                stale_after_seconds=stale_after,
                sampled_at=data.get("sampledAt") or data.get("timestamp"),
                request_id=data.get("requestId"),
                request_started_mono=start_mono,
                response_received_mono=end_mono,
            )

        if resp.status_code == 429:
            retry_after = _parse_retry_after(resp, default=2)
            raise ApiError(
                "We could not verify your assigned Cloud PC. Try again.",
                status_code=429,
                is_rate_limited=True,
                retry_after_seconds=retry_after,
            )
        if resp.status_code in (401, 403):
            raise ApiError(
                "Your sign-in session expired. Sign in again.",
                status_code=resp.status_code,
                is_auth_expired=True,
            )
        raise ApiError(
            "We could not verify your assigned Cloud PC. Try again.",
            status_code=resp.status_code,
        )

    def request_session_grant(self, broker_base_url: str, access_token: str) -> SessionGrant:
        if not access_token:
            raise ApiError("Your sign-in session expired. Sign in again.", is_auth_expired=True)

        url = f"{broker_base_url.strip().rstrip('/')}/v1/session-grants"
        try:
            resp = self._http.post(
                url,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={},
                timeout=self.timeout_seconds,
            )
        except requests.Timeout as exc:
            raise ApiError(
                "We could not reach the session broker in time. Try again.",
                is_network_error=True,
            ) from exc
        except requests.RequestException as exc:
            raise ApiError(
                "We could not authorize your remote desktop session. Try again.",
                is_network_error=True,
            ) from exc
        end_mono = time.monotonic()

        if resp.status_code in (200, 201):
            try:
                data = resp.json()
            except Exception as exc:
                raise ApiError("We could not authorize your remote desktop session. Try again.") from exc
            grant_token = str(data.get("grant") or "").strip()
            cert_raw = data.get("rdpCertificate") or {}
            fingerprint = str(cert_raw.get("fingerprintSha256") or "").strip()
            if not grant_token:
                raise ApiError("We could not authorize your remote desktop session. Try again.")
            if not fingerprint:
                raise ApiError(
                    "The remote computer's security certificate could not be verified. Contact the lab administrator."
                )
            relay_path = str(data.get("relayPath") or "/v1/rdp").strip() or "/v1/rdp"
            return SessionGrant(
                grant=grant_token,
                expires_at=str(data.get("expiresAt") or ""),
                relay_path=relay_path,
                rdp_certificate=RdpCertificatePin(
                    mode=str(cert_raw.get("mode") or "LEAF_X509_DER_SHA256"),
                    fingerprint_sha256=fingerprint,
                ),
                request_id=data.get("requestId"),
                received_at_mono=end_mono,
                max_duration_seconds=60,
            )

        if resp.status_code == 429:
            retry_after = _parse_retry_after(resp, default=10)
            msg = _parse_error_message(
                resp,
                f"Too many connection attempts. Try again in {retry_after} seconds.",
            )
            raise ApiError(
                msg,
                status_code=429,
                is_rate_limited=True,
                retry_after_seconds=retry_after,
            )
        if resp.status_code in (401, 403):
            raise ApiError(
                "Your sign-in session expired. Sign in again.",
                status_code=resp.status_code,
                is_auth_expired=True,
            )
        raise ApiError(
            _parse_error_message(resp, "We could not authorize your remote desktop session. Try again."),
            status_code=resp.status_code,
        )

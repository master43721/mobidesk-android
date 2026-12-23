package com.mobidesk.android.data

import com.mobidesk.android.BuildConfig
import io.github.jan.supabase.SupabaseClient
import io.github.jan.supabase.auth.SignOutScope
import io.github.jan.supabase.auth.auth
import io.github.jan.supabase.auth.exception.AuthErrorCode
import io.github.jan.supabase.auth.exception.AuthRestException
import io.github.jan.supabase.auth.providers.builtin.Email
import io.github.jan.supabase.auth.status.SessionStatus
import io.github.jan.supabase.auth.user.UserInfo
import io.github.jan.supabase.postgrest.from
import io.github.jan.supabase.postgrest.postgrest
import io.github.jan.supabase.postgrest.query.Columns
import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

interface AuthRepository {
    val sessionStatus: Flow<SessionStatus>
    fun currentUser(): UserInfo?
    suspend fun currentAccessToken(): String?
    suspend fun signIn(email: String, password: String)
    suspend fun signOutCurrentSession()
    suspend fun clearLocalSession()
    suspend fun requestPasswordReset(email: String)
    suspend fun updatePassword(password: String)
    suspend fun signOut()
}

interface WorkspaceRepository {
    suspend fun loadFor(userId: String): StudentWorkspaceResult
    suspend fun heartbeatVm(vmId: String): Boolean = true
    suspend fun releaseVm(vmId: String): Boolean = true
}

class SupabaseAuthRepository(private val client: SupabaseClient) : AuthRepository {
    override val sessionStatus get() = client.auth.sessionStatus

    override fun currentUser(): UserInfo? = client.auth.currentUserOrNull()

    override suspend fun currentAccessToken(): String? = client.auth.currentAccessTokenOrNull()

    override suspend fun signIn(email: String, password: String) {
        client.auth.signInWith(Email) {
            this.email = email
            this.password = password
        }
    }

    override suspend fun requestPasswordReset(email: String) {
        client.auth.resetPasswordForEmail(
            email = email,
            redirectUrl = BuildConfig.AUTH_RECOVERY_URI
        )
    }

    override suspend fun updatePassword(password: String) {
        client.auth.updateUser {
            this.password = password
        }
    }

    override suspend fun signOutCurrentSession() {
        client.auth.signOut(scope = SignOutScope.LOCAL)
    }

    override suspend fun clearLocalSession() {
        client.auth.clearSession()
    }

    override suspend fun signOut() {
        signOutCurrentSession()
    }
}

class StudentWorkspaceRepository(private val client: SupabaseClient) : WorkspaceRepository {
    override suspend fun loadFor(userId: String): StudentWorkspaceResult {
        if (userId.isBlank()) {
            return StudentWorkspaceResult.AccountNotProvisioned
        }
        val profiles = client.from("students").select(
            columns = Columns.list("id", "name", "college")
        ) {
            filter {
                eq("id", userId)
            }
        }.decodeList<StudentProfile>()

        val profile = profiles.firstOrNull()
            ?: return StudentWorkspaceResult.AccountNotProvisioned

        val claimedVms = client.postgrest.rpc(function = "claim_vm")
            .decodeList<VmSummary>()

        if (claimedVms.isEmpty()) {
            return StudentWorkspaceResult.PoolBusy(profile)
        }

        return resolve(profile, claimedVms)
    }

    override suspend fun heartbeatVm(vmId: String): Boolean {
        if (vmId.isBlank()) return false
        return client.postgrest.rpc(
            function = "heartbeat_vm",
            parameters = buildJsonObject { put("p_vm_id", vmId) }
        ).decodeAs<Boolean>()
    }

    override suspend fun releaseVm(vmId: String): Boolean {
        if (vmId.isBlank()) return false
        return client.postgrest.rpc(
            function = "release_vm",
            parameters = buildJsonObject { put("p_vm_id", vmId) }
        ).decodeAs<Boolean>()
    }

    companion object {
        fun resolve(
            profile: StudentProfile?,
            assignedVms: List<VmSummary>
        ): StudentWorkspaceResult {
            if (profile == null) return StudentWorkspaceResult.AccountNotProvisioned
            return when {
                assignedVms.isEmpty() -> StudentWorkspaceResult.NoAssignment(profile)
                assignedVms.size == 1 -> {
                    val vm = assignedVms.first()
                    if (vm.id.isBlank() || vm.name.isBlank()) {
                        StudentWorkspaceResult.AssignmentInvalid(
                            profile = profile,
                            reason = "Corrupt assignment data: VM identifier or name is blank"
                        )
                    } else {
                        val derivedTag = "asg_tag_${vm.id}"
                        StudentWorkspaceResult.Assigned(
                            profile = profile,
                            assignedWorkspace = AssignedWorkspace(
                                displayLabel = vm.name,
                                assignmentTag = derivedTag,
                                hostname = vm.hostname,
                                vmId = vm.id,
                                lanUrl = vm.lanUrl,
                                brokerPort = vm.brokerPort
                            )
                        )
                    }
                }
                else -> StudentWorkspaceResult.AssignmentInvalid(
                    profile = profile,
                    reason = "Multiple assignments detected"
                )
            }
        }
    }
}

@Serializable
data class StudentProfile(
    val id: String,
    val name: String,
    val college: String
)

@Serializable
data class VmSummary(
    val id: String,
    val name: String,
    val hostname: String? = null,
    @SerialName("lan_url")
    val lanUrl: String? = null,
    @SerialName("broker_port")
    val brokerPort: Int? = null,
    val status: String? = null
)

data class AssignedWorkspace(
    val displayLabel: String,
    val assignmentTag: String,
    val hostname: String? = null,
    val vmId: String? = null,
    val lanUrl: String? = null,
    val brokerPort: Int? = null
)

sealed interface StudentWorkspaceResult {
    data object AccountNotProvisioned : StudentWorkspaceResult

    data class NoAssignment(
        val profile: StudentProfile
    ) : StudentWorkspaceResult

    data class PoolBusy(
        val profile: StudentProfile
    ) : StudentWorkspaceResult

    data class AssignmentInvalid(
        val profile: StudentProfile,
        val reason: String
    ) : StudentWorkspaceResult

    data class Assigned(
        val profile: StudentProfile,
        val assignedWorkspace: AssignedWorkspace
    ) : StudentWorkspaceResult

    // Backwards compatibility during transition
    data class Ready(
        val profile: StudentProfile,
        val assignedVms: List<VmSummary>
    ) : StudentWorkspaceResult
}

object AuthErrorMessages {
    fun safeMessage(error: Throwable): String {
        if (error is AuthRestException) {
            when (error.errorCode) {
                AuthErrorCode.InvalidCredentials ->
                    return "The email or password is incorrect."
                AuthErrorCode.EmailNotConfirmed ->
                    return "Confirm your school email before signing in."
                AuthErrorCode.EmailAddressNotAuthorized ->
                    return "Recovery email delivery is not configured for this recipient. Contact your institution's MobiDesk administrator."
                AuthErrorCode.OverEmailSendRateLimit ->
                    return "Too many recovery emails have been sent. Please wait before requesting another."
                AuthErrorCode.OverRequestRateLimit ->
                    return "Too many sign-in requests have been made. Please wait before retrying."
                AuthErrorCode.FlowStateExpired,
                AuthErrorCode.FlowStateNotFound,
                AuthErrorCode.OtpExpired,
                AuthErrorCode.BadCodeVerifier ->
                    return "This recovery link has expired or has already been used. Please request a new recovery link."
                else -> { /* fall through to message checks */ }
            }
        }

        val message = error.message.orEmpty().lowercase()
        val errorType = error.javaClass.name.lowercase()
        return when {
            "invalid_credentials" in message || "invalid login credentials" in message || "invalid password" in message ->
                "The email or password is incorrect."
            "email_not_confirmed" in message || "email not confirmed" in message ->
                "Confirm your school email before signing in."
            "email_address_not_authorized" in message || "email address not authorized" in message ->
                "Recovery email delivery is not configured for this recipient. Contact your institution's MobiDesk administrator."
            "over_email_send_rate_limit" in message || "email rate limit" in message ->
                "Too many recovery emails have been sent. Please wait before requesting another."
            "over_request_rate_limit" in message || "request rate limit" in message ->
                "Too many sign-in requests have been made. Please wait before retrying."
            "flow_state_expired" in message || "flow_state_not_found" in message || "otp_expired" in message || "bad_code_verifier" in message ->
                "This recovery link has expired or has already been used. Please request a new recovery link."
            error is java.io.IOException || "network" in message || "timeout" in message || "connect" in message || "host" in message || "unreachable" in message || "socket" in message || "network" in errorType || "timeout" in errorType || "unknownhost" in errorType || "socket" in errorType ->
                "We couldn't reach the sign-in service. Check your connection and try again."
            else ->
                "We couldn't complete that request. Please try again."
        }
    }
}

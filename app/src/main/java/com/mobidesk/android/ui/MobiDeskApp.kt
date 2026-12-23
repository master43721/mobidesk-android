package com.mobidesk.android.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.ChevronRight
import androidx.compose.material.icons.outlined.Computer
import androidx.compose.material.icons.outlined.Dock
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.HourglassEmpty
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.PowerSettingsNew
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material.icons.outlined.SyncProblem
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.mobidesk.android.MobiDeskUiState
import com.mobidesk.android.MobiDeskViewModel
import com.mobidesk.android.R
import com.mobidesk.android.data.AuthLevel
import com.mobidesk.android.data.RdpTransport
import com.mobidesk.android.data.StudentWorkspaceResult
import com.mobidesk.android.data.VmLifecycle
import com.mobidesk.android.data.VmStatusSample

private enum class SignedOutRoute { SIGN_IN, RESET_REQUEST }

@Composable
fun MobiDeskApp(
    viewModel: MobiDeskViewModel,
    onNavigateToConnect: () -> Unit = {},
    onLaunchSession: () -> Unit = {}
) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var email by rememberSaveable { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var route by rememberSaveable { mutableStateOf(SignedOutRoute.SIGN_IN.name) }
    var showSettings by rememberSaveable { mutableStateOf(false) }
    val uiPrefs = remember(context) {
        context.getSharedPreferences("mobidesk_ui_prefs", android.content.Context.MODE_PRIVATE)
    }
    var onboardingCompleted by rememberSaveable {
        mutableStateOf(uiPrefs.getBoolean("onboarding_completed", false))
    }
    var showGuide by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(state.isAuthenticated) {
        if (state.isAuthenticated) password = ""
    }

    LaunchedEffect(Unit) {
        viewModel.navigateToConnectEvent.collect {
            onNavigateToConnect()
        }
    }

    LaunchedEffect(Unit) {
        viewModel.navigateToSessionEvent.collect {
            if (onLaunchSession != {}) {
                onLaunchSession()
            } else {
                val sessionIntent = android.content.Intent(context, com.mobidesk.android.rdp.RdpSessionActivity::class.java)
                context.startActivity(sessionIntent)
            }
        }
    }

    BackHandler(enabled = showGuide || state.isPasswordRecovery || state.isRecoveryInterrupted || route != SignedOutRoute.SIGN_IN.name || showSettings) {
        when {
            showGuide -> showGuide = false
            state.isPasswordRecovery -> viewModel.cancelPasswordRecovery()
            state.isRecoveryInterrupted -> viewModel.retryRecoveryAfterInterruption()
            showSettings -> showSettings = false
            else -> route = SignedOutRoute.SIGN_IN.name
        }
    }

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = Color(0xFF0B0F19)
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .navigationBarsPadding()
        ) {
        when {
            state.isRestoringSession -> LoadingScreen(stringResource(R.string.checking_status))
            state.isRecoveryInterrupted -> RecoveryInterruptedScreen(
                state = state,
                onRequestNewLink = {
                    viewModel.retryRecoveryAfterInterruption()
                    route = SignedOutRoute.RESET_REQUEST.name
                },
                onBackToSignIn = {
                    viewModel.retryRecoveryAfterInterruption()
                    route = SignedOutRoute.SIGN_IN.name
                }
            )
            state.isPasswordRecovery -> PasswordRecoveryScreen(
                state = state,
                onSave = viewModel::updateRecoveredPassword,
                onBack = viewModel::cancelPasswordRecovery
            )
            !state.isAuthenticated && (!onboardingCompleted || showGuide) -> OnboardingScreen(
                onComplete = {
                    uiPrefs.edit().putBoolean("onboarding_completed", true).apply()
                    onboardingCompleted = true
                    showGuide = false
                }
            )
            !state.isAuthenticated && route == SignedOutRoute.RESET_REQUEST.name -> PasswordResetRequestScreen(
                state = state,
                email = email,
                onEmailChange = { email = it },
                onSend = { viewModel.requestPasswordReset(email) },
                onBack = { route = SignedOutRoute.SIGN_IN.name },
                onClearMessages = viewModel::clearMessages
            )
            !state.isAuthenticated -> SignInScreen(
                state = state,
                email = email,
                onEmailChange = { email = it },
                password = password,
                onPasswordChange = { password = it },
                onSignIn = { viewModel.signIn(email, password) },
                onForgotPassword = {
                    viewModel.clearMessages()
                    route = SignedOutRoute.RESET_REQUEST.name
                },
                onShowGuide = { showGuide = true }
            )
            showSettings -> SettingsScreen(
                state = state,
                onBack = { showSettings = false },
                onSignOut = {
                    password = ""
                    viewModel.signOut()
                },
                onSignOutDeviceOnly = {
                    showSettings = false
                    password = ""
                    viewModel.signOutDeviceOnly()
                }
            )
            state.authLevel == AuthLevel.RECOVERY_ONLY -> {
                LoadingScreen("Verifying recovery link…")
            }
            state.authLevel == AuthLevel.FULLY_AUTHENTICATED -> {
                when {
                    state.isLoadingWorkspace && state.workspace == null -> LoadingScreen("Loading your assigned workspace")
                    state.workspace == StudentWorkspaceResult.AccountNotProvisioned -> AccountNotProvisionedScreen(
                        state = state,
                        onSignOut = viewModel::signOut
                    )
                    state.workspace is StudentWorkspaceResult.NoAssignment -> NoAssignmentScreen(
                        state = state,
                        onRetry = viewModel::retryWorkspaceLoad,
                        onSignOut = viewModel::signOut
                    )
                    state.workspace is StudentWorkspaceResult.PoolBusy -> PoolBusyScreen(
                        state = state,
                        onRetry = viewModel::retryWorkspaceLoad,
                        onSignOut = viewModel::signOut
                    )
                    state.workspace is StudentWorkspaceResult.AssignmentInvalid -> AssignmentInvalidScreen(
                        state = state,
                        onRetry = viewModel::retryWorkspaceLoad,
                        onSignOut = viewModel::signOut
                    )
                    state.workspace is StudentWorkspaceResult.Assigned -> DashboardScreen(
                        state = state,
                        assigned = state.workspace as StudentWorkspaceResult.Assigned,
                        onSettings = { showSettings = true },
                        onRefresh = viewModel::refreshStatus,
                        onConnect = viewModel::connect,
                        onSignOut = viewModel::signOut,
                        onSignOutDeviceOnly = viewModel::signOutDeviceOnly
                    )
                    state.workspace is StudentWorkspaceResult.Ready -> {
                        val ready = state.workspace as StudentWorkspaceResult.Ready
                        if (ready.assignedVms.isEmpty()) {
                            NoAssignmentScreen(
                                state = state,
                                onRetry = viewModel::retryWorkspaceLoad,
                                onSignOut = viewModel::signOut
                            )
                        } else {
                            DashboardScreen(
                                state = state,
                                assigned = StudentWorkspaceResult.Assigned(
                                    profile = ready.profile,
                                    assignedWorkspace = com.mobidesk.android.data.AssignedWorkspace(
                                        displayLabel = ready.assignedVms.first().name,
                                        assignmentTag = "asg_tag_${ready.assignedVms.first().id}",
                                        hostname = ready.assignedVms.first().hostname
                                    )
                                ),
                                onSettings = { showSettings = true },
                                onRefresh = viewModel::refreshStatus,
                                onConnect = viewModel::connect,
                                onSignOut = viewModel::signOut,
                                onSignOutDeviceOnly = viewModel::signOutDeviceOnly
                            )
                        }
                    }
                    else -> WorkspaceErrorScreen(
                        state = state,
                        onRetry = viewModel::retryWorkspaceLoad,
                        onSignOut = viewModel::signOut
                    )
                }
            }
            else -> SignInScreen(
                state = state,
                email = email,
                onEmailChange = { email = it },
                password = password,
                onPasswordChange = { password = it },
                onSignIn = { viewModel.signIn(email, password) },
                onForgotPassword = {
                    viewModel.clearMessages()
                    route = SignedOutRoute.RESET_REQUEST.name
                },
                onShowGuide = { showGuide = true }
            )
        }
        }

        if (state.showGuestCredentialPrompt) {
            WindowsCredentialDialog(
                onDismiss = viewModel::onGuestCredentialPromptDismissed,
                onConnect = viewModel::onGuestCredentialsSubmitted
            )
        }
    }
}

@Composable
private fun DashboardScreen(
    state: MobiDeskUiState,
    assigned: StudentWorkspaceResult.Assigned,
    onSettings: () -> Unit,
    onRefresh: () -> Unit,
    onConnect: () -> Unit,
    onSignOut: () -> Unit,
    onSignOutDeviceOnly: () -> Unit = {}
) {
    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp, vertical = 20.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        // Clean Top Bar with Brand, User ID, and Quick Actions
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically
        ) {
            BrandMark(size = 40.dp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    text = stringResource(R.string.app_name),
                    style = MaterialTheme.typography.titleLarge.copy(
                        fontWeight = FontWeight.Bold,
                        color = Color(0xFFF8FAFC)
                    )
                )
                Text(
                    text = state.email ?: assigned.profile.name,
                    style = MaterialTheme.typography.bodySmall.copy(
                        color = Color(0xFF94A3B8)
                    ),
                    maxLines = 1
                )
            }
            IconButton(
                onClick = onSettings,
                modifier = Modifier.semantics { contentDescription = "Settings" }
            ) {
                Icon(
                    Icons.Outlined.Settings,
                    contentDescription = null,
                    tint = Color(0xFF94A3B8)
                )
            }
            IconButton(
                onClick = onSignOut,
                modifier = Modifier.semantics { contentDescription = "Sign out" }
            ) {
                Icon(
                    Icons.Outlined.PowerSettingsNew,
                    contentDescription = null,
                    tint = Color(0xFFEF4444)
                )
            }
        }

        state.infoMessage?.let { InlineNotice(it, isError = false) }
        if (state.errorMessage != null) InlineNotice(state.errorMessage, isError = true)

        Column {
            Text(
                stringResource(R.string.welcome_student, assigned.profile.name),
                style = MaterialTheme.typography.headlineMedium.copy(
                    fontWeight = FontWeight.SemiBold,
                    color = Color(0xFFF8FAFC)
                )
            )
            if (assigned.profile.college.isNotBlank()) {
                Spacer(Modifier.height(4.dp))
                Text(
                    assigned.profile.college,
                    style = MaterialTheme.typography.bodyMedium,
                    color = Color(0xFF94A3B8)
                )
            }
        }

        CloudPcCard(
            displayLabel = assigned.assignedWorkspace.displayLabel,
            sample = state.statusSample,
            statusAgeText = state.statusAgeText,
            isCheckingStatus = state.isCheckingStatus,
            isConnectingSession = state.isConnectingSession,
            isConnectEnabled = state.isConnectEnabled,
            isLanDirect = state.isLanDirect,
            onRefresh = onRefresh,
            onConnect = onConnect
        )

        DockPlaceholderCard()

        TextButton(
            onClick = onSignOut,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(
                stringResource(R.string.sign_out),
                color = Color(0xFFEF4444)
            )
        }

        if (state.signOutFailed) {
            Button(
                onClick = onSignOutDeviceOnly,
                modifier = Modifier.fillMaxWidth().height(48.dp),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.errorContainer,
                    contentColor = MaterialTheme.colorScheme.onErrorContainer
                )
            ) {
                Text(stringResource(R.string.sign_out_device_only))
            }
        }
    }
}

@Composable
private fun CloudPcCard(
    displayLabel: String,
    sample: VmStatusSample?,
    statusAgeText: String?,
    isCheckingStatus: Boolean,
    isConnectingSession: Boolean = false,
    isConnectEnabled: Boolean,
    isLanDirect: Boolean = false,
    onRefresh: () -> Unit,
    onConnect: () -> Unit
) {
    val isOnline = sample?.lifecycle == VmLifecycle.RUNNING && sample?.rdpTransport == RdpTransport.RDP_NEGOTIATION_OK
    val isPending = sample?.lifecycle == VmLifecycle.STARTING || sample?.rdpTransport == RdpTransport.TCP_REACHABLE

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = Color(0xFF131A2A)),
        border = BorderStroke(1.dp, Color(0xFF243047))
    ) {
        Column(
            Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Surface(
                    Modifier.size(46.dp),
                    shape = RoundedCornerShape(14.dp),
                    color = Color(0xFF064E3B)
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            Icons.Outlined.Computer,
                            contentDescription = null,
                            tint = Color(0xFF10B981)
                        )
                    }
                }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text(
                        text = displayLabel,
                        style = MaterialTheme.typography.titleLarge.copy(
                            fontWeight = FontWeight.Bold,
                            color = Color(0xFFF8FAFC)
                        )
                    )
                    Text(
                        stringResource(R.string.assignment_verified),
                        style = MaterialTheme.typography.bodySmall,
                        color = Color(0xFF94A3B8)
                    )
                    if (isLanDirect) {
                        Spacer(Modifier.height(4.dp))
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = Color(0xFF0C2D48),
                            border = BorderStroke(1.dp, Color(0xFF0284C7))
                        ) {
                            Text(
                                text = stringResource(R.string.lan_direct_badge),
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
                                fontSize = 10.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = Color(0xFF38BDF8)
                            )
                        }
                    }
                }

                // Status pill
                val (pillBg, pillBorder, pillText, pillLabel) = when {
                    isOnline -> Quadruple(Color(0xFF064E3B), Color(0xFF059669), Color(0xFF34D399), "Online")
                    isPending -> Quadruple(Color(0xFF451A03), Color(0xFFD97706), Color(0xFFFBBF24), "Starting...")
                    else -> Quadruple(Color(0xFF381116), Color(0xFFEF4444).copy(alpha = 0.5f), Color(0xFFFCA5A5), "Offline")
                }
                Surface(
                    shape = RoundedCornerShape(20.dp),
                    color = pillBg,
                    border = BorderStroke(1.dp, pillBorder)
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Box(
                            modifier = Modifier
                                .size(6.dp)
                                .clip(CircleShape)
                                .background(pillText)
                        )
                        Spacer(Modifier.width(6.dp))
                        Text(
                            text = pillLabel,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = pillText
                        )
                    }
                }
            }

            HorizontalDivider(color = Color(0xFF243047))

            val (lifecycleLabel, lifecycleDesc) = getLifecycleCopy(sample?.lifecycle)
            StatusRow(
                heading = stringResource(R.string.lifecycle_heading),
                label = lifecycleLabel,
                description = lifecycleDesc,
                icon = when (sample?.lifecycle) {
                    VmLifecycle.RUNNING -> Icons.Outlined.CheckCircle
                    VmLifecycle.STOPPED, VmLifecycle.STOPPING, VmLifecycle.ERROR -> Icons.Outlined.ErrorOutline
                    VmLifecycle.STARTING -> Icons.Outlined.HourglassEmpty
                    else -> Icons.Outlined.PowerSettingsNew
                }
            )

            HorizontalDivider(color = Color(0xFF243047).copy(alpha = 0.5f))

            val (transportLabel, transportDesc) = getTransportCopy(sample?.rdpTransport)
            StatusRow(
                heading = stringResource(R.string.transport_heading),
                label = transportLabel,
                description = transportDesc,
                icon = when (sample?.rdpTransport) {
                    RdpTransport.RDP_NEGOTIATION_OK -> Icons.Outlined.CheckCircle
                    RdpTransport.TCP_UNREACHABLE -> Icons.Outlined.ErrorOutline
                    RdpTransport.TCP_REACHABLE -> Icons.Outlined.SyncProblem
                    else -> Icons.Outlined.Schedule
                }
            )

            val ageDisplay = if (isCheckingStatus) {
                stringResource(R.string.checking_status)
            } else {
                statusAgeText ?: stringResource(R.string.status_not_checked_yet)
            }
            Text(
                text = ageDisplay,
                style = MaterialTheme.typography.bodySmall,
                color = Color(0xFF94A3B8),
                modifier = Modifier.semantics {
                    liveRegion = LiveRegionMode.Polite
                }
            )

            // Prominent Full-Width Connect Button
            Button(
                onClick = onConnect,
                enabled = isConnectEnabled && !isCheckingStatus && !isConnectingSession,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(52.dp)
                    .semantics {
                        contentDescription = if (isConnectEnabled) "Connect to Cloud PC" else "Connect unavailable"
                    },
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = Color(0xFF10B981),
                    contentColor = Color.White,
                    disabledContainerColor = Color(0xFF1E293B),
                    disabledContentColor = Color(0xFF64748B)
                )
            ) {
                if (isCheckingStatus || isConnectingSession) {
                    CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp, color = Color.White)
                } else {
                    Text(
                        stringResource(R.string.connect),
                        style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold)
                    )
                }
            }

            Button(
                onClick = onRefresh,
                enabled = !isCheckingStatus,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(46.dp),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = Color(0xFF1A2234),
                    contentColor = Color(0xFF94A3B8)
                )
            ) {
                Icon(Icons.Outlined.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(
                    stringResource(R.string.refresh_status),
                    style = MaterialTheme.typography.labelLarge
                )
            }
        }
    }
}

private data class Quadruple<A, B, C, D>(val first: A, val second: B, val third: C, val fourth: D)

@Composable
private fun StatusRow(
    heading: String,
    label: String,
    description: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector
) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
        Icon(
            icon,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.size(22.dp)
        )
        Spacer(Modifier.width(10.dp))
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
                text = "$heading: $label",
                style = MaterialTheme.typography.titleSmall
            )
            Text(
                text = description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun DockPlaceholderCard() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.35f))
    ) {
        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(
                Icons.Outlined.Dock,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(28.dp)
            )
            Spacer(Modifier.width(12.dp))
            Column {
                Text(
                    stringResource(R.string.dock_placeholder_title),
                    style = MaterialTheme.typography.titleSmall
                )
                Spacer(Modifier.height(2.dp))
                Text(
                    stringResource(R.string.dock_placeholder_desc),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun PoolBusyScreen(state: MobiDeskUiState, onRetry: () -> Unit, onSignOut: () -> Unit) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            BrandLockup()
            Spacer(Modifier.height(48.dp))
            Text(stringResource(R.string.pool_busy_title), style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(12.dp))
            Text(
                stringResource(R.string.error_pool_busy),
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(24.dp))
            Button(onClick = onRetry, modifier = Modifier.fillMaxWidth().height(50.dp), shape = RoundedCornerShape(14.dp)) {
                Text(stringResource(R.string.try_again))
            }
            TextButton(onClick = onSignOut, modifier = Modifier.fillMaxWidth()) {
                Text(stringResource(R.string.sign_out))
            }
        }
    }
}

@Composable
private fun NoAssignmentScreen(state: MobiDeskUiState, onRetry: () -> Unit, onSignOut: () -> Unit) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            BrandLockup()
            Spacer(Modifier.height(48.dp))
            Text(stringResource(R.string.your_cloud_pc), style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(12.dp))
            Text(
                stringResource(R.string.error_assign_01),
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(24.dp))
            Button(onClick = onRetry, modifier = Modifier.fillMaxWidth().height(50.dp), shape = RoundedCornerShape(14.dp)) {
                Text(stringResource(R.string.try_again))
            }
            TextButton(onClick = onSignOut, modifier = Modifier.fillMaxWidth()) {
                Text(stringResource(R.string.sign_out))
            }
        }
    }
}

@Composable
private fun AssignmentInvalidScreen(state: MobiDeskUiState, onRetry: () -> Unit, onSignOut: () -> Unit) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            BrandLockup()
            Spacer(Modifier.height(48.dp))
            Text("Assignment review needed", style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(12.dp))
            Text(
                stringResource(R.string.error_assign_03),
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(24.dp))
            Button(onClick = onRetry, modifier = Modifier.fillMaxWidth().height(50.dp), shape = RoundedCornerShape(14.dp)) {
                Text(stringResource(R.string.try_again))
            }
            TextButton(onClick = onSignOut, modifier = Modifier.fillMaxWidth()) {
                Text(stringResource(R.string.sign_out))
            }
        }
    }
}

@Composable
private fun AccountNotProvisionedScreen(state: MobiDeskUiState, onSignOut: () -> Unit) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            BrandLockup()
            Spacer(Modifier.height(48.dp))
            Text("Account setup needed", style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(12.dp))
            Text(
                "This signed-in account does not have an active student profile. Ask your institution to verify its MobiDesk roster before trying again.",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(20.dp))
            state.email?.let { Text(it, style = MaterialTheme.typography.titleMedium) }
            Spacer(Modifier.height(24.dp))
            Button(onClick = onSignOut, modifier = Modifier.fillMaxWidth().height(50.dp), shape = RoundedCornerShape(14.dp)) {
                Text(stringResource(R.string.sign_out))
            }
        }
    }
}

@Composable
private fun WorkspaceErrorScreen(state: MobiDeskUiState, onRetry: () -> Unit, onSignOut: () -> Unit) {
    val isSessionEnded = state.errorMessage == null && state.infoMessage != null
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            BrandLockup()
            Spacer(Modifier.height(42.dp))
            Text(
                if (isSessionEnded) "Session ended" else "Workspace unavailable",
                style = MaterialTheme.typography.headlineMedium
            )
            Spacer(Modifier.height(12.dp))
            Text(
                state.errorMessage ?: state.infoMessage ?: stringResource(R.string.error_assign_02),
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(22.dp))
            Button(onClick = onRetry, modifier = Modifier.fillMaxWidth().height(50.dp), shape = RoundedCornerShape(14.dp)) {
                Text(if (isSessionEnded) "Start new session" else stringResource(R.string.try_again))
            }
            TextButton(onClick = onSignOut, modifier = Modifier.fillMaxWidth()) {
                Text(stringResource(R.string.sign_out))
            }
        }
    }
}

@Composable
private fun SettingsScreen(
    state: MobiDeskUiState,
    onBack: () -> Unit,
    onSignOut: () -> Unit,
    onSignOutDeviceOnly: () -> Unit = {}
) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(18.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back") }
            Text(stringResource(R.string.account_settings), style = MaterialTheme.typography.headlineSmall)
        }
        state.infoMessage?.let { InlineNotice(it, isError = false) }
        state.errorMessage?.let { InlineNotice(it, isError = true) }
        ServiceNotice(
            icon = Icons.Outlined.Shield,
            title = "School account",
            body = "Your signed-in identity is verified by Supabase Auth and scoped by database row-level security."
        )
        SettingRow("Signed-in account", state.email ?: "Verified school account")
        SettingRow("Profile and VM assignment", "Loaded from the signed-in account's access policies")
        SettingRow("Remote desktop", "Managed securely via MobiDesk control plane")
        Button(
            onClick = onSignOut,
            modifier = Modifier.fillMaxWidth().height(50.dp),
            shape = RoundedCornerShape(14.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.surfaceVariant,
                contentColor = MaterialTheme.colorScheme.onSurface
            )
        ) { Text(stringResource(R.string.sign_out)) }
        if (state.signOutFailed) {
            Button(
                onClick = onSignOutDeviceOnly,
                modifier = Modifier.fillMaxWidth().height(48.dp),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.errorContainer,
                    contentColor = MaterialTheme.colorScheme.onErrorContainer
                )
            ) { Text(stringResource(R.string.sign_out_device_only)) }
        }
    }
}

@Composable
private fun SignInScreen(
    state: MobiDeskUiState,
    email: String,
    onEmailChange: (String) -> Unit,
    password: String,
    onPasswordChange: (String) -> Unit,
    onSignIn: () -> Unit,
    onForgotPassword: () -> Unit,
    onShowGuide: () -> Unit = {}
) {
    var passwordVisible by rememberSaveable { mutableStateOf(false) }
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 24.dp, vertical = 28.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            // Clean Centered Logo & Title
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                BrandMark(size = 56.dp)
                Spacer(Modifier.height(14.dp))
                Text(
                    text = stringResource(R.string.app_name),
                    style = MaterialTheme.typography.headlineMedium.copy(
                        fontWeight = FontWeight.Bold,
                        color = Color(0xFFF8FAFC)
                    )
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    text = stringResource(R.string.app_tagline),
                    style = MaterialTheme.typography.bodyMedium.copy(
                        color = Color(0xFF94A3B8)
                    )
                )
            }

            Spacer(Modifier.height(10.dp))
            TextButton(
                onClick = onShowGuide,
                modifier = Modifier.align(Alignment.End)
            ) {
                Text(
                    "View guide",
                    style = MaterialTheme.typography.labelSmall,
                    color = Color(0xFF94A3B8)
                )
            }

            Spacer(Modifier.height(24.dp))
            Text(
                text = "Sign in to your Cloud PC",
                style = MaterialTheme.typography.titleLarge.copy(
                    fontWeight = FontWeight.SemiBold,
                    color = Color(0xFFF8FAFC)
                )
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = "Use your institutional student email to access your Windows VM.",
                style = MaterialTheme.typography.bodyMedium,
                color = Color(0xFF94A3B8)
            )

            Spacer(Modifier.height(24.dp))
            OutlinedTextField(
                value = email,
                onValueChange = onEmailChange,
                modifier = Modifier.fillMaxWidth(),
                label = { Text("School email") },
                singleLine = true,
                enabled = !state.isBusy,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                shape = RoundedCornerShape(14.dp)
            )

            Spacer(Modifier.height(14.dp))
            OutlinedTextField(
                value = password,
                onValueChange = onPasswordChange,
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Password") },
                singleLine = true,
                enabled = !state.isBusy,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                visualTransformation = if (passwordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                trailingIcon = {
                    IconButton(onClick = { passwordVisible = !passwordVisible }) {
                        Icon(
                            if (passwordVisible) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility,
                            contentDescription = if (passwordVisible) "Hide password" else "Show password",
                            tint = Color(0xFF94A3B8)
                        )
                    }
                },
                shape = RoundedCornerShape(14.dp)
            )

            // Prominent Inline Red Error Banner
            if (state.errorMessage != null) {
                Spacer(Modifier.height(16.dp))
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    color = Color(0xFF381116),
                    border = BorderStroke(1.dp, Color(0xFFEF4444).copy(alpha = 0.6f))
                ) {
                    Row(
                        modifier = Modifier.padding(14.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.ErrorOutline,
                            contentDescription = "Error",
                            tint = Color(0xFFEF4444),
                            modifier = Modifier.size(20.dp)
                        )
                        Spacer(Modifier.width(10.dp))
                        Text(
                            text = state.errorMessage,
                            color = Color(0xFFFCA5A5),
                            style = MaterialTheme.typography.bodyMedium.copy(
                                fontWeight = FontWeight.SemiBold,
                                lineHeight = 20.sp
                            )
                        )
                    }
                }
            }

            if (!state.serviceConfigured) {
                Spacer(Modifier.height(12.dp))
                InlineNotice("This build is missing its Supabase client configuration. Sign-in is disabled.", isError = false)
            }

            Spacer(Modifier.height(20.dp))
            Button(
                onClick = onSignIn,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(52.dp),
                enabled = state.serviceConfigured && !state.isBusy && email.isNotBlank() && password.isNotBlank(),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = Color(0xFF10B981),
                    contentColor = Color.White,
                    disabledContainerColor = Color(0xFF1E293B),
                    disabledContentColor = Color(0xFF64748B)
                )
            ) {
                if (state.isBusy) {
                    CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp, color = Color.White)
                } else {
                    Text(
                        "Sign in",
                        style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold)
                    )
                    Spacer(Modifier.width(8.dp))
                    Icon(Icons.Outlined.ChevronRight, contentDescription = null, modifier = Modifier.size(18.dp))
                }
            }

            TextButton(
                onClick = onForgotPassword,
                modifier = Modifier.align(Alignment.End)
            ) {
                Text(
                    "Forgot password?",
                    color = Color(0xFF94A3B8),
                    style = MaterialTheme.typography.labelMedium
                )
            }

            Spacer(Modifier.height(16.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    Icons.Outlined.Lock,
                    contentDescription = null,
                    tint = Color(0xFF94A3B8),
                    modifier = Modifier.size(16.dp)
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    "Accounts are provisioned by your institution; self-registration is not available.",
                    style = MaterialTheme.typography.bodySmall,
                    color = Color(0xFF94A3B8)
                )
            }

            Spacer(Modifier.height(16.dp))
            ServiceNotice(
                icon = Icons.Outlined.Shield,
                title = "Protected by your school account",
                body = "MobiDesk checks the signed-in account against its student profile and assignment policies."
            )
            Spacer(Modifier.height(28.dp))
        }
    }
}

@Composable
private fun PasswordResetRequestScreen(
    state: MobiDeskUiState,
    email: String,
    onEmailChange: (String) -> Unit,
    onSend: () -> Unit,
    onBack: () -> Unit,
    onClearMessages: () -> Unit
) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back") }
            BrandLockup()
            Spacer(Modifier.height(40.dp))
            Text("Reset your password", style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(10.dp))
            Text(
                "We'll send a recovery link if this school account can receive email.",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(24.dp))
            OutlinedTextField(
                value = email,
                onValueChange = { onClearMessages(); onEmailChange(it) },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("School email") },
                singleLine = true,
                enabled = !state.isBusy,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                shape = RoundedCornerShape(14.dp)
            )
            state.errorMessage?.let { Spacer(Modifier.height(12.dp)); InlineNotice(it, isError = true) }
            state.infoMessage?.let { Spacer(Modifier.height(12.dp)); InlineNotice(it, isError = false) }
            Spacer(Modifier.height(18.dp))
            Button(
                onClick = onSend,
                modifier = Modifier.fillMaxWidth().height(52.dp),
                enabled = state.serviceConfigured && !state.isBusy && email.isNotBlank(),
                shape = RoundedCornerShape(14.dp)
            ) {
                if (state.isBusy) CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                else Text("Send recovery link")
            }
            Spacer(Modifier.height(16.dp))
            if (!state.serviceConfigured) InlineNotice("Supabase is not configured in this build.", isError = false)
        }
    }
}

@Composable
private fun PasswordRecoveryScreen(
    state: MobiDeskUiState,
    onSave: (String, String) -> Unit,
    onBack: () -> Unit
) {
    var password by remember { mutableStateOf("") }
    var confirmation by remember { mutableStateOf("") }
    var passwordVisible by rememberSaveable { mutableStateOf(false) }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back") }
            BrandLockup()
            Spacer(Modifier.height(40.dp))
            Text("Choose a new password", style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(10.dp))
            Text(
                if (state.isAuthenticated) "Enter a new password for your school account."
                else "Verifying your secure recovery link…",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(24.dp))
            PasswordField(
                value = password,
                onValueChange = { password = it },
                label = "New password",
                visible = passwordVisible,
                onToggleVisibility = { passwordVisible = !passwordVisible },
                enabled = state.isAuthenticated && !state.isBusy
            )
            Spacer(Modifier.height(14.dp))
            PasswordField(
                value = confirmation,
                onValueChange = { confirmation = it },
                label = "Confirm new password",
                visible = passwordVisible,
                onToggleVisibility = { passwordVisible = !passwordVisible },
                enabled = state.isAuthenticated && !state.isBusy
            )
            state.errorMessage?.let { Spacer(Modifier.height(12.dp)); InlineNotice(it, isError = true) }
            Spacer(Modifier.height(18.dp))
            Button(
                onClick = { onSave(password, confirmation) },
                modifier = Modifier.fillMaxWidth().height(52.dp),
                enabled = state.isAuthenticated && !state.isBusy && password.isNotBlank() && confirmation.isNotBlank(),
                shape = RoundedCornerShape(14.dp)
            ) {
                if (state.isBusy) CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                else Text("Update password")
            }
        }
    }
}

@Composable
private fun RecoveryInterruptedScreen(
    state: MobiDeskUiState,
    onRequestNewLink: () -> Unit,
    onBackToSignIn: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Column(
            modifier = Modifier
                .widthIn(max = 520.dp)
                .fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            BrandLockup()
            Spacer(Modifier.height(16.dp))
            Text("Recovery link interrupted", style = MaterialTheme.typography.headlineMedium)
            Text(
                "Your password recovery flow was interrupted before completion. For security, incomplete recovery sessions cannot be resumed automatically. Please request a new recovery link.",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            state.errorMessage?.let { InlineNotice(it, isError = true) }
            state.infoMessage?.let { InlineNotice(it, isError = false) }
            Spacer(Modifier.height(8.dp))
            Button(
                onClick = onRequestNewLink,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(50.dp),
                shape = RoundedCornerShape(14.dp)
            ) {
                Text("Request new recovery link")
            }
            TextButton(
                onClick = onBackToSignIn,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Back to sign in")
            }
        }
    }
}

@Composable
private fun LoadingScreen(message: String) {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(14.dp)) {
            CircularProgressIndicator()
            Text(message, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun BrandLockup() {
    Row(verticalAlignment = Alignment.CenterVertically) {
        BrandMark(size = 46.dp)
        Spacer(Modifier.width(12.dp))
        Column {
            Text(
                stringResource(R.string.app_name),
                style = MaterialTheme.typography.titleLarge.copy(
                    fontWeight = FontWeight.Bold,
                    color = Color(0xFFF8FAFC)
                )
            )
            Text(
                stringResource(R.string.app_tagline),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.primary
            )
        }
    }
}

@Composable
private fun PasswordField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    visible: Boolean,
    onToggleVisibility: () -> Unit,
    enabled: Boolean
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = Modifier.fillMaxWidth(),
        label = { Text(label) },
        singleLine = true,
        enabled = enabled,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
        visualTransformation = if (visible) VisualTransformation.None else PasswordVisualTransformation(),
        trailingIcon = {
            IconButton(onClick = onToggleVisibility, enabled = enabled) {
                Icon(if (visible) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility, contentDescription = if (visible) "Hide password" else "Show password")
            }
        },
        shape = RoundedCornerShape(14.dp)
    )
}

@Composable
private fun ServiceNotice(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    body: String
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = Color(0xFF131A2A)),
        border = BorderStroke(1.dp, Color(0xFF243047))
    ) {
        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.Top) {
            Icon(icon, contentDescription = null, tint = Color(0xFF10B981), modifier = Modifier.size(21.dp))
            Spacer(Modifier.width(12.dp))
            Column {
                Text(title, style = MaterialTheme.typography.titleMedium.copy(color = Color(0xFFF8FAFC)))
                Spacer(Modifier.height(4.dp))
                Text(body, style = MaterialTheme.typography.bodyMedium, color = Color(0xFF94A3B8))
            }
        }
    }
}

@Composable
private fun InlineNotice(message: String, isError: Boolean) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = if (isError) Color(0xFF381116) else Color(0xFF131A2A),
        border = BorderStroke(1.dp, if (isError) Color(0xFFEF4444).copy(alpha = 0.6f) else Color(0xFF243047)),
        shape = RoundedCornerShape(12.dp)
    ) {
        Text(
            message,
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
            style = MaterialTheme.typography.bodyMedium,
            color = if (isError) Color(0xFFFCA5A5) else Color(0xFF94A3B8)
        )
    }
}

@Composable
private fun SettingRow(label: String, value: String) {
    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
        Text(label, style = MaterialTheme.typography.titleMedium)
        Text(value, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        HorizontalDivider(Modifier.padding(top = 7.dp), color = MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
    }
}

@Composable
private fun getLifecycleCopy(lifecycle: VmLifecycle?): Pair<String, String> {
    return when (lifecycle) {
        VmLifecycle.STOPPED -> stringResource(R.string.lifecycle_stopped_label) to stringResource(R.string.lifecycle_stopped_desc)
        VmLifecycle.STARTING -> stringResource(R.string.lifecycle_starting_label) to stringResource(R.string.lifecycle_starting_desc)
        VmLifecycle.RUNNING -> stringResource(R.string.lifecycle_running_label) to stringResource(R.string.lifecycle_running_desc)
        VmLifecycle.STOPPING -> stringResource(R.string.lifecycle_stopping_label) to stringResource(R.string.lifecycle_stopping_desc)
        VmLifecycle.ERROR -> stringResource(R.string.lifecycle_error_label) to stringResource(R.string.lifecycle_error_desc)
        VmLifecycle.UNKNOWN, null -> stringResource(R.string.lifecycle_unknown_label) to stringResource(R.string.lifecycle_unknown_desc)
    }
}

@Composable
private fun getTransportCopy(transport: RdpTransport?): Pair<String, String> {
    return when (transport) {
        RdpTransport.NOT_CHECKED -> stringResource(R.string.transport_not_checked_label) to stringResource(R.string.transport_not_checked_desc)
        RdpTransport.TCP_UNREACHABLE -> stringResource(R.string.transport_tcp_unreachable_label) to stringResource(R.string.transport_tcp_unreachable_desc)
        RdpTransport.TCP_REACHABLE -> stringResource(R.string.transport_tcp_reachable_label) to stringResource(R.string.transport_tcp_reachable_desc)
        RdpTransport.RDP_NEGOTIATION_OK -> stringResource(R.string.transport_rdp_negotiation_ok_label) to stringResource(R.string.transport_rdp_negotiation_ok_desc)
        RdpTransport.UNKNOWN, null -> stringResource(R.string.transport_unknown_label) to stringResource(R.string.transport_unknown_desc)
    }
}

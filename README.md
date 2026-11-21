<p align="center">
  <img src="docs/assets/banner.svg" alt="MobiDesk Banner" width="100%">
</p>

# MobiDesk Android

MobiDesk is a zero-trust, enterprise-grade native Android client connecting students securely to their assigned Windows Cloud PC and Virtual Desktop Infrastructure (VDI). Built with native Kotlin, Jetpack Compose, and an official FreeRDP (C/C++ via JNI/NDK) remote desktop engine, MobiDesk eliminates credential leakage, unverified network forwarding, and insecure client configuration.

> **Governance Authority:** [`AGENTS.md`](AGENTS.md) & [`docs/MANDATORY_LIVE_DRILL_POLICY.md`](docs/MANDATORY_LIVE_DRILL_POLICY.md)  
> **Normative Product Authority:** [`docs/MobiDesk_PRD_v1.2.pdf`](docs/MobiDesk_PRD_v1.2.pdf)  
> **Trunk Staging Status:** `main@9284385` serves as an owner-approved staging candidate. Per the Terminal Acceptance Invariant, acceptance is marked exclusively by `fp-NN-accepted` milestone tags following physical live demonstration on target hardware.

---

## 1. System Architecture & Tech Stack

```
┌────────────────────────────────────────────────────────────────────────┐
│                        MobiDesk Android Client                         │
│                                                                        │
│   ┌──────────────────────────┐      ┌──────────────────────────────┐   │
│   │ Jetpack Compose UI       │      │  FreeRDP Engine (JNI / NDK)  │   │
│   │ • Edge-to-Edge Display   │      │  • Pinned upstream v3.32.0   │   │
│   │ • Relative Trackpad Mode │      │  • Native SessionView        │   │
│   │ • 2-Finger Scroll & Zoom │      │  • NLA CredSSP Handshake     │   │
│   │ • Floating Control Pill  │      │  • FLAG_SECURE Viewport      │   │
│   └────────────┬─────────────┘      └──────────────▲───────────────┘   │
│                │                                   │                   │
│   ┌────────────▼─────────────┐      ┌──────────────┴───────────────┐   │
│   │ Supabase Auth & RLS      │      │  Protected Local Bridge      │   │
│   │ • PKCE Recovery Callback │      │  • Dynamic loopback port     │   │
│   │ • Single Active VM Rule  │      │  • Immediate listener close  │   │
│   │ • Scoped Row Queries     │      │  • Anti-hijack peer binding  │   │
│   └────────────┬─────────────┘      └──────────────▲───────────────┘   │
└────────────────┼───────────────────────────────────┼───────────────────┘
                 │ (HTTPS / JWT)                     │ (Binary WSS / 101)
                 ▼                                   │
┌────────────────────────────────┐                   │
│  MobiDesk Zero-Trust Broker    ├───────────────────┘
│  • GET /v1/vm-status (64 KB)   │
│  • POST /v1/session-grants     │
│  • WSS /v1/rdp Binary Relay    │
└────────────────┬───────────────┘
                 │ (Private TCP / 3389)
                 ▼
┌────────────────────────────────┐
│  Assigned Windows Cloud PC     │
│  • Network Level Auth (NLA)    │
│  • Strict Leaf Certificate Pin │
└────────────────────────────────┘
```

### Core Technologies
- **Native Android:** Written exclusively in Kotlin and Jetpack Compose (Material 3). Zero cross-platform overhead (no Flutter, React Native, or webviews).
- **FreeRDP Core Submodule:** Pinned upstream FreeRDP v3.32.0 at `d27a4f7c1c63b62a5e60e5d939ad116cfb58ffc1` in `third_party/FreeRDP`. Native libraries compiled for `arm64-v8a` and `x86_64`.
- **Reproducible CMake Shadowing:** Custom CMake overlays (`cmake/freerdp/External*.cmake`) and deterministic dependency caching (`scripts/fetch_freerdp_deps.py`) eliminate upstream 504 network timeouts.
- **Modern Android 15/16 Compliance:** Strict 16KB memory page alignment via `zipalign -p 16` and full V1/V2/V3 multi-scheme APK signing.

---

## 2. Key Capabilities & Implemented Features

### 🔐 Zero-Trust Authentication & Session Lifecycle (FP-01)
- Supabase email/password sign-in and Keystore-backed session restoration.
- Discrete `AuthLevel` state machine (`SIGNED_OUT`, `RECOVERY_ONLY`, `FULLY_AUTHENTICATED`).
- Fail-closed password recovery via custom URI PKCE callback (`com.mobidesk.android://auth-callback/recovery`).
- Safe error mapping preserving account anonymity (no user enumeration, no stack traces).
- Offline fallback and device-local sign-out (`SignOutScope.LOCAL`).

### 🖥️ Student Workspace & Cloud PC Dashboard (FP-02)
- Strict RLS-scoped assignment resolution enforcing the exactly-one-active-VM rule.
- Single Cloud PC card with live lifecycle (`RUNNING`, `STOPPED`, `STARTING`, `UNKNOWN`) and transport state rendering.
- Monotonic 15-second freshness indicator; transitions safely to "Stale" without unprompted background polling.
- Connect affordance with on-tap status re-verification per AMD-01.

### 🛡️ Windows Guest Credential Zeroization & Privacy (FP-05)
- Dedicated Windows lab credential prompt separating campus VM credentials from Supabase accounts.
- Credentials stored exclusively in mutable `CharArray` buffers.
- Guaranteed in-memory zeroization (`\u0000`) on submit, cancel, or session termination via `useBlock` try-finally blocks.
- `FLAG_SECURE` applied to the native session window, preventing Android screenshot capture and task switcher previews.

### ⚡ Session Broker Handshake & WebSocket Relay (FP-06, FP-07)
- Single-use session grant tokens (`POST /v1/session-grants`) with strict 60-second TTL and client-destination rejection.
- RFC 6455 bi-directional binary WebSocket relay (`GET /v1/rdp`) with protocol validation.
- Bounded 64 KB status stream parser with RFC-compliant HTTP 429 `Retry-After` handling.

### 🔒 Protected Transport Bridge & Certificate Pinning (FP-08, FP-10)
- `LocalRdpBridge` starts an ephemeral loopback listener (`127.0.0.1:<port>`), accepts exactly one connection from FreeRDP, and immediately closes the listener (anti-hijack protection).
- Strict leaf certificate verification (`RdpCertificateVerifier`): remote Windows VM X.509 certificate SHA-256 fingerprint is verified against the session grant. Mismatches abort immediately (`REJECT`).

### 🎮 Fluid Mobile Interaction & UX Hardening
- **Edge-to-Edge Fullscreen Display:** Full-bleed landscape presentation.
- **Relative Trackpad Mode:** Fluid mouse pointer navigation with single-cursor alignment.
- **Two-Finger Scrolling:** Natural vertical viewport scrolling.
- **Pinch-to-Zoom:** Hardware-accelerated desktop magnification.
- **Draggable Control Pill:** Non-intrusive floating HUD providing one-tap session disconnect, virtual keyboard toggle, and status indicators.

---

## 3. Automated Test Verification Ledger

The codebase maintains **93 automated tests** with a **100% pass rate** across 15 test suites:

```text
======================================================================
MobiDesk Automated Verification Summary: 93/93 Tests Passing
======================================================================
  • JVM Unit Tests (:app:testDebugUnitTest):             89 / 89 PASS (100%)
  • Compose Instrumentation (:app:connectedDebugAndroidTest): 4 / 4 PASS (100%)
  • Live-Drill Gate Harness (verify_live_drill_gate.py):      7 / 7 PASS (100%)
  • On-Disk Kit Integrity Check:                             PASS (Zero Violations)
======================================================================
```

### Complete Test Suite Breakdown

| Category | Suite File | Tests | Scope & Invariants Verified | Status |
|---|---|:---:|---|:---:|
| **Auth** | `AuthErrorMessagesTest.kt` | 10 | Error code mapping, zero token leaks, rate limit copy | **PASS** |
| **Auth** | `RecoveryStateStoreTest.kt` | 6 | SHA-256 fingerprinting, replay rejection, TTL pruning | **PASS** |
| **Auth** | `MobiDeskViewModelTest.kt` | 24 | Cold start, session restore, local sign-out, PKCE flow | **PASS** |
| **App** | `MobiDeskApplicationTest.kt` | 1 | Encrypted session manager initialization | **PASS** |
| **Workspace** | `ConnectPolicyTest.kt` | 4 | Monotonic 15s age, truth table, handoff eligibility | **PASS** |
| **Workspace** | `MobiDeskFp02Test.kt` | 5 | Concurrent load, tag-mismatch recovery, rate limits | **PASS** |
| **Workspace** | `StudentAssignmentResolutionTest.kt` | 6 | Exactly-one VM rule, blank ID/name fail-closed | **PASS** |
| **Broker** | `StatusRepositoryContractTest.kt` | 9 | 64 KB cap, 429 Retry-After, blank token fast-fail | **PASS** |
| **Broker** | `SessionGrantRepositoryTest.kt` | 6 | Grant parsing, 60s TTL, certificate pin extraction | **PASS** |
| **Relay** | `StandardRdpRelayClientTest.kt` | 3 | RFC 6455 binary frames, text frame protocol abort | **PASS** |
| **Bridge** | `LocalRdpBridgeTest.kt` | 3 | Ephemeral loopback, single-peer accept, anti-hijack | **PASS** |
| **Security** | `WindowsGuestCredentialsTest.kt` | 5 | Mutable `CharArray`, `\u0000` zeroization, clean toString | **PASS** |
| **Security** | `RdpCertificateVerifierTest.kt` | 7 | Strict SHA-256 cert pin matching, fail-closed reject | **PASS** |
| **UI Test** | `MobiDeskSmokeTest.kt` | 3 | Unauthenticated UI, password recovery route, dashboard | **PASS** |
| **UI Test** | `WindowsCredentialDialogUiTest.kt` | 1 | Credential modal isolation and validation | **PASS** |

See [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) and [`docs/ANDROID_BUILD_REPORT.md`](docs/ANDROID_BUILD_REPORT.md) for full execution logs and method catalogues.

---

## 4. Security Invariants & Governance

1. **Zero Credential / Token Leakage:** Passwords, Supabase JWTs, session grants, and PKCE verifiers must never appear in Logcat, navigation arguments, saved state, or exception messages.
2. **Keystore-Backed Encrypted Storage:** Tokens and credentials stored at rest use Android Keystore-backed `EncryptedSharedPreferences`.
3. **Least Privilege Client:** The Android client is never given a Supabase `service_role` key, admin token, or hypervisor credentials.
4. **Endpoint Redaction:** Internal VM hostnames, private IPs (10.x, 172.x, 192.168.x), and raw internal port numbers (e.g. TCP/3389) are never displayed in the student user interface.
5. **Fail-Closed Certificate Pinning:** If a Windows VM certificate does not match the session grant fingerprint, the connection is dropped immediately without user override.

---

## 5. Building and Testing Locally

### Prerequisites
- **JDK:** OpenJDK 21 LTS
- **Android SDK:** Platform API 37, Build-Tools 37.0.0
- **CMake & NDK:** CMake 4.1.2+, NDK 28.0.12674687
- **Assembler:** NASM (required for x86_64 OpenH264 build)

### Build Steps

```bash
# 1. Clone repository with submodules
git clone --recurse-submodules https://github.com/master43721/mobidesk-android.git
cd mobidesk-android

# 2. Configure local properties (Supabase publishable key only)
cp local.properties.example local.properties

# 3. Execute unit tests
./gradlew :app:testDebugUnitTest

# 4. Build debug APK
./gradlew :app:assembleDebug

# 5. Run documentation and gate integrity verification
python3 scripts/verify_live_drill_gate.py
powershell -ExecutionPolicy Bypass -File scripts/check-docs.ps1
powershell -ExecutionPolicy Bypass -File scripts/check-traceability.ps1
```

---

## 6. Mandatory Terminal Acceptance Invariant (Live Drill Gate)

Per [`docs/MANDATORY_LIVE_DRILL_POLICY.md`](docs/MANDATORY_LIVE_DRILL_POLICY.md), no feature point is accepted simply because code compiles or unit tests pass. Acceptance strictly requires all 6 criteria:

```text
FP Acceptance = (Implementation == PASS)
              ∧ (Automated Tests == PASS)
              ∧ (Build Verification == PASS)
              ∧ (Independent Code Review == PASS)
              ∧ (Physical Live Drill == PASS)
              ∧ (Project Owner Decision == ACCEPTED)
```

### Live Drill Kits

| Kit Identifier | Target Subsystem | Status | Handoff Package |
|:---:|---|:---:|:---:|
| **FP-01** | Authentication, Session State & Recovery | `READY FOR OWNER` | [`docs/live-drills/FP-01/`](docs/live-drills/FP-01/) |
| **FP-02** | Student Workspace & Cloud PC Dashboard | `READY FOR OWNER` | [`docs/live-drills/FP-02/`](docs/live-drills/FP-02/) |
| **FP-05** | FreeRDP Native Pipeline & Desktop Viewport | `READY FOR OWNER` | [`docs/live-drills/FP-05/`](docs/live-drills/FP-05/) |
| **BLD-01** | Session Broker Deployment & Relay | `READY FOR OWNER` | [`docs/live-drills/BLD-01/`](docs/live-drills/BLD-01/) |
| **SPK-01** | FreeRDP Transport Spike | `READY FOR OWNER` | [`docs/live-drills/SPK-01/`](docs/live-drills/SPK-01/) |

---

## 7. Canonical Documentation Index

All canonical documentation resides in [`/docs/`](docs/):
- **System Architecture & Contracts:** [`docs/TECHNICAL_SPEC.md`](docs/TECHNICAL_SPEC.md) · [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md)
- **UI/UX Flow & Gestures:** [`docs/DESIGN.md`](docs/DESIGN.md)
- **Quality & Verification:** [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) · [`docs/ANDROID_BUILD_REPORT.md`](docs/ANDROID_BUILD_REPORT.md) · [`docs/LIVE_DRILL_GATE_VERIFICATION.md`](docs/LIVE_DRILL_GATE_VERIFICATION.md) · [`docs/FEATURE_ACCEPTANCE_CHECKLIST.md`](docs/FEATURE_ACCEPTANCE_CHECKLIST.md)
- **Security & Threat Model:** [`docs/SECURITY.md`](docs/SECURITY.md) · [`docs/SECURITY_THREAT_MODEL.md`](docs/SECURITY_THREAT_MODEL.md)
- **Administrative Model:** [`docs/ADMIN_ACCOUNT_MODEL.md`](docs/ADMIN_ACCOUNT_MODEL.md)
- **Traceability & History:** [`docs/PRD_TRACEABILITY.md`](docs/PRD_TRACEABILITY.md) · [`docs/CHANGELOG.md`](docs/CHANGELOG.md) · [`docs/DECISIONS.md`](docs/DECISIONS.md)

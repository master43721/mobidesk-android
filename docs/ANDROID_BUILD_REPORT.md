# MobiDesk Android — Engineering Build & Test Verification Report

**Document Version:** 2.0  
**Report Date:** 21 November 2026  
**Governing Authorities:** `AGENTS.md` & `docs/MANDATORY_LIVE_DRILL_POLICY.md`  
**Repository:** `master43721/mobidesk-android`  
**Trunk HEAD Commit:** `9284385` (`feat(ux): edge-to-edge display, single cursor, pinch-zoom, draggable pill & release signing`)  
**Status:** Build, Automated Tests & Release Signing Verified (Staging Candidate; Awaiting Physical Live-Drill Gate)  

---

## 1. Executive Summary

MobiDesk is a zero-trust, enterprise-grade native Android client for college Windows Cloud PCs and Virtual Desktop Infrastructure (VDI). The project implements a native Jetpack Compose student dashboard and a high-performance native FreeRDP (C/C++ via JNI/NDK) desktop rendering engine.

This report documents the end-to-end build verification, automated test suites (89 JVM unit tests and 4 Compose instrumentation tests), native dependency caching, 16KB page-size zipalign alignment, and Android V1/V2/V3 signature scheme compliance.

In accordance with `AGENTS.md` and `docs/MANDATORY_LIVE_DRILL_POLICY.md`, while all automated test suites and build verifications pass at 100%, code residing on `main` serves as an owner-approved staging candidate pending physical live demonstration on target hardware.

---

## 2. Toolchain & Build Environment

| Component | Pinned Version / Specification | Notes / Configuration |
|---|---|---|
| **Java Development Kit** | OpenJDK 21.0.13 (LTS) | 64-Bit Server VM Microsoft-15780113 |
| **Gradle** | 9.6.1 Wrapper | Pinned in `gradle/wrapper/gradle-wrapper.properties` |
| **Android Gradle Plugin** | 9.0.0 | Configured in `build.gradle` |
| **Android SDK Platform** | API Level 37 (Android 16 DP) | Target & Compile SDK: `37`, Minimum SDK: `29` |
| **Android Build-Tools** | 37.0.0 | Official SDK build tools |
| **CMake** | 4.1.2 | Pinned in `app/build.gradle` and root |
| **Android NDK** | 28.0.12674687 | JNI toolchain for `arm64-v8a` and `x86_64` |
| **Assembler (NASM)** | 2.16+ | Required for x86_64 OpenH264 native codec compilation |
| **FreeRDP Core** | v3.32.0 (`d27a4f7c1c63b62a5e60e5d939ad116cfb58ffc1`) | Pinned Git submodule in `third_party/FreeRDP` |

---

## 3. Automated Test Suite Execution Ledger

The repository enforces a comprehensive automated test matrix spanning unit logic, cryptographic verifiers, HTTP/WebSocket contract suites, and Compose UI smoke tests.

### 3.1 Unit Test Execution Matrix (`:app:testDebugUnitTest`)

**Total Unit Tests:** **89 tests**  
**Pass Rate:** **100% (89 Passed, 0 Failed, 0 Skipped)**  

| Test Suite File | Count | Scope & Verification Invariants | Result |
|---|:---:|---|:---:|
| `AuthErrorMessagesTest.kt` | 10 | Validates that Supabase Auth error codes map safely to user-facing copy without exposing backend endpoints, stack traces, or account existence. | **PASS** |
| `ConnectPolicyTest.kt` | 4 | Verifies monotonic age calculation (15s freshness window), truth table for Connect availability, handoff eligibility, and assignmentTag consistency. | **PASS** |
| `LocalRdpBridgeTest.kt` | 3 | Proves loopback dynamic port binding, single-peer accept with immediate listener closure (anti-hijack), and pre-connect buffering. | **PASS** |
| `MobiDeskApplicationTest.kt` | 1 | Ensures application-level session manager initializes safely with encrypted storage providers. | **PASS** |
| `MobiDeskFp02Test.kt` | 5 | Validates concurrent assignment and status loading, tag-mismatch recovery, rate-limit cooldown, and manual refresh state updates. | **PASS** |
| `MobiDeskViewModelTest.kt` | 24 | Tests cold-start session restoration, provisioned login, invalid credentials, local sign-out, PKCE callback flows, and offline fallback. | **PASS** |
| `RdpCertificateVerifierTest.kt` | 7 | Tests strict SHA-256 leaf certificate fingerprint matching (`ACCEPT_TEMPORARY`), colon/case normalization, and fail-closed rejection (`REJECT`). | **PASS** |
| `RecoveryStateStoreTest.kt` | 6 | Validates SHA-256 callback fingerprinting, monotonic expiry, replay prevention, and storage pruning at capacity. | **PASS** |
| `SessionGrantRepositoryTest.kt` | 6 | Tests single-use grant parsing, blank token fast-fail, 429 Retry-After parsing, and 401/403 session expiration mapping. | **PASS** |
| `StandardRdpRelayClientTest.kt` | 3 | Verifies RFC 6455 WebSocket binary frame piping, protocol error handling on unexpected text frames, and multi-frame reassembly. | **PASS** |
| `StatusRepositoryContractTest.kt` | 9 | Tests broker `GET /v1/vm-status` contract, 64 KB payload stream capping, 429 Retry-After handling, blank token fast-fail, and 403 handling. | **PASS** |
| `StudentAssignmentResolutionTest.kt` | 6 | Verifies RLS assignment decoding, exactly-one active VM rule, blank ID/name fail-closed rejection, and duplicate conflict handling. | **PASS** |
| `WindowsGuestCredentialsTest.kt` | 5 | Confirms mutable `CharArray` credential handling, in-memory zeroization (`\u0000`), `useBlock` auto-clearing, and zero-leakage `toString()`. | **PASS** |

### 3.2 Instrumentation UI Tests (`:app:connectedDebugAndroidTest`)

**Total Instrumentation Tests:** **4 tests**  
**Pass Rate:** **100%**  

| Test Suite File | Count | Scope & Verification Invariants | Result |
|---|:---:|---|:---:|
| `MobiDeskSmokeTest.kt` | 3 | Verifies sign-in screen contains zero fake/demo bypasses, password reset route opens cleanly, and authenticated dashboard renders correctly. | **PASS** |
| `WindowsCredentialDialogUiTest.kt` | 1 | Validates that Windows guest credential modal isolates input fields, validates input states, and does not leak input characters. | **PASS** |

### 3.3 Process & Gate Verification (`scripts/verify_live_drill_gate.py`)

**Total Process Verification Tests:** **7 tests + On-Disk Audit**  
**Pass Rate:** **100% (7/7 Process Tests Passed, Zero Premature Acceptance Violations)**  

- Confirms that passing automated tests alone cannot mark a feature accepted.
- Confirms that generated APKs without physical Owner execution remain unaccepted.
- Verifies rejection of missing sign-off blocks, tampered manifests, and unexecuted PR steps.
- Scans on-disk live drill kits (`BLD-01`, `FP-01`, `FP-02`, `FP-05`, `SPK-01`).

---

## 4. Native Pipeline & Subsystem Architecture

### 4.1 Official FreeRDP Submodule & CMake Shadowing
Upstream FreeRDP is pinned at commit `d27a4f7c1c63b62a5e60e5d939ad116cfb58ffc1` in `third_party/FreeRDP`. To guarantee reproducible CI builds and eliminate upstream HTTP 504 timeouts (e.g. SourceForge `libpng` tarballs), the build utilizes local CMake shadows (`cmake/freerdp/External*.cmake`) and deterministic dependency caching (`scripts/fetch_freerdp_deps.py`).

### 4.2 Local Transport Bridge (`LocalRdpBridge.kt`)
Because FreeRDP's Android wrapper requires a socket connection, `LocalRdpBridge` starts an ephemeral loopback listener (`127.0.0.1:<random-port>`). To prevent same-device port hijacking:
1. It accepts exactly **one** local connection.
2. It immediately closes the listening server socket.
3. It pipes bytes bidirectionally between the local FreeRDP socket and the authenticated WebSocket relay stream (`StandardRdpRelayClient`).

### 4.3 Windows Guest Credential Zeroization (`WindowsGuestCredentials.kt`)
To satisfy PRD §9 security controls:
- Windows guest credentials are stored in mutable `CharArray` buffers.
- Upon completion of the NLA handshake or on user dismissal, buffers are overwritten with `\u0000`.
- Memory is zeroed inside a `useBlock` try-finally pattern, preventing credential retention in JVM heap dumps.

### 4.4 Strict Certificate Pinning (`RdpCertificateVerifier.kt`)
During the RDP CredSSP negotiation, the remote Windows VM presents an X.509 leaf certificate:
- The certificate fingerprint is computed via SHA-256.
- It is compared against the expected fingerprint issued in the single-use broker session grant (`POST /v1/session-grants`).
- Matching certificates return `2` (`ACCEPT_TEMPORARY`). Mismatches return `0` (`REJECT`), immediately dropping the connection.

### 4.5 User Experience & Interaction Hardening
Recent trunk enhancements (`1231d26`, `9284385`) introduced:
- **Edge-to-Edge Immersive Display:** Seamless full-screen presentation in landscape orientation.
- **Trackpad & Gesture Controls:** Relative pointer mode, 2-finger vertical scrolling, single cursor alignment, and fluid multi-touch.
- **Pinch-to-Zoom:** Smooth hardware-accelerated viewport zoom.
- **Draggable Control Pill:** Non-intrusive floating HUD providing quick access to disconnect, keyboard toggle, and session statistics.
- **Screen Privacy:** `FLAG_SECURE` applied to the native session window, preventing Android screenshot captures and recent-task previews.

---

## 5. Artifact Packaging, Alignment & Signing

### 5.1 Android 15/16 16KB Page-Size Alignment
Modern Android operating systems enforce 16KB memory page alignment for ELF binaries. The build pipeline runs the official 16KB zipalign tool:
```bash
zipalign -p -f -v 16 app-debug-unaligned.apk app-debug.apk
```

### 5.2 Multi-Scheme Release Signing (V1, V2, V3)
Release builds are signed using `apksigner` supporting APK Signature Scheme v1 (JAR signing), v2 (APK Signing Block), and v3 (Key rotation):
```bash
apksigner sign --ks release.keystore --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true app-release.apk
apksigner verify --verbose app-release.apk
```

---

## 6. Summary Status & Next Steps

| Subsystem / Requirement | Automated Tests | Build / CI Status | Physical Live Drill Gate | Owner Sign-Off |
|---|:---:|:---:|:---:|:---:|
| **Authentication & Profile Scoping (FP-01)** | 40 / 40 Passed | Verified | `READY FOR OWNER` | Pending Owner Demonstration |
| **Student Workspace & Dashboard (FP-02)** | 55 / 55 Passed | Verified | `READY FOR OWNER` | Pending Owner Demonstration |
| **Assignment Resolution (FP-03)** | 61 / 61 Passed | Verified | `NOT REQUESTED` | Gated on FP-01/02 |
| **VM Status Readiness Probe (FP-04)** | 63 / 63 Passed | Verified | `NOT REQUESTED` | Gated on FP-01/02 |
| **FreeRDP Native Pipeline (FP-05..11)** | 89 / 89 Passed | Verified | `READY FOR OWNER` | Pending Owner Demonstration |

All technical implementations and automated verifications are 100% complete. In strict adherence to `docs/MANDATORY_LIVE_DRILL_POLICY.md`, final acceptance and milestone tagging (`fp-01-accepted`, etc.) await the Project Owner's physical demonstration on Android target hardware.

package com.mobidesk.android

import com.mobidesk.android.data.StudentProfile
import com.mobidesk.android.data.StudentWorkspaceRepository
import com.mobidesk.android.data.StudentWorkspaceResult
import com.mobidesk.android.data.VmSummary
import com.mobidesk.android.network.BrokerEndpointResolver
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class R2VmPoolAndLanDirectTest {

    private val profile = StudentProfile(
        id = "student-1",
        name = "Test Student",
        college = "Engineering"
    )

    @Test
    fun resolvePopulatesLanUrlAndVmId() {
        val vm = VmSummary(
            id = "640bfd92-7418-4266-b439-2a39169d7b2e",
            name = "win-01",
            hostname = "https://example.trycloudflare.com",
            lanUrl = "http://172.16.33.250:8101",
            brokerPort = 8101,
            status = "in_use"
        )
        val result = StudentWorkspaceRepository.resolve(profile, listOf(vm))
        assertTrue(result is StudentWorkspaceResult.Assigned)
        val workspace = (result as StudentWorkspaceResult.Assigned).assignedWorkspace
        assertEquals("640bfd92-7418-4266-b439-2a39169d7b2e", workspace.vmId)
        assertEquals("http://172.16.33.250:8101", workspace.lanUrl)
        assertEquals(8101, workspace.brokerPort)
        assertEquals("https://example.trycloudflare.com", workspace.hostname)
    }

    @Test
    fun brokerEndpointResolver_prefersLanDirectWhenHealthy() = runTest {
        val probed = mutableListOf<String>()
        val resolved = BrokerEndpointResolver.resolve(
            lanUrl = "http://172.16.33.250:8101/",
            tunnelUrl = "https://example.trycloudflare.com/",
            fallbackUrl = "https://fallback.supabase.co",
            healthProbe = { url ->
                probed.add(url)
                true
            }
        )
        assertEquals(listOf("http://172.16.33.250:8101"), probed)
        assertEquals("http://172.16.33.250:8101", resolved.baseUrl)
        assertTrue(resolved.isLanDirect)
    }

    @Test
    fun brokerEndpointResolver_fallsBackToTunnelWhenLanUnreachable() = runTest {
        val resolved = BrokerEndpointResolver.resolve(
            lanUrl = "http://172.16.33.250:8101",
            tunnelUrl = "https://example.trycloudflare.com/",
            fallbackUrl = "https://fallback.supabase.co",
            healthProbe = { false }
        )
        assertEquals("https://example.trycloudflare.com", resolved.baseUrl)
        assertFalse(resolved.isLanDirect)
    }

    @Test
    fun brokerEndpointResolver_skipsProbeWhenLanUrlBlank() = runTest {
        var probed = false
        val resolved = BrokerEndpointResolver.resolve(
            lanUrl = "  ",
            tunnelUrl = "https://example.trycloudflare.com",
            fallbackUrl = "https://fallback.supabase.co",
            healthProbe = {
                probed = true
                true
            }
        )
        assertFalse(probed)
        assertEquals("https://example.trycloudflare.com", resolved.baseUrl)
        assertFalse(resolved.isLanDirect)
    }
}

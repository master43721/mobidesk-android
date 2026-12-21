package com.mobidesk.android.network

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL

data class ResolvedBrokerEndpoint(
    val baseUrl: String,
    val isLanDirect: Boolean
)

/**
 * Resolves the broker endpoint for R2 LAN Direct First -> Cloudflare Tunnel Fallback.
 *
 * If [lanUrl] is present and `${lanUrl}/health` responds HTTP 200 within [probeTimeoutMs]
 * (default 2s), traffic routes over LAN Direct. Otherwise it falls back to [tunnelUrl]
 * (Cloudflare Tunnel HTTPS/WSS) or [fallbackUrl].
 */
object BrokerEndpointResolver {

    const val DEFAULT_PROBE_TIMEOUT_MS = 2000

    suspend fun resolve(
        lanUrl: String?,
        tunnelUrl: String?,
        fallbackUrl: String,
        healthProbe: suspend (String) -> Boolean = { candidate -> probeHealth(candidate, DEFAULT_PROBE_TIMEOUT_MS) }
    ): ResolvedBrokerEndpoint {
        val normalizedLan = normalizeHttpUrl(lanUrl)
        val normalizedTunnel = normalizeHttpUrl(tunnelUrl)
        val normalizedFallback = normalizeHttpUrl(fallbackUrl) ?: fallbackUrl.trim().trimEnd('/')

        if (normalizedLan != null) {
            val reachable = try {
                healthProbe(normalizedLan)
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                false
            }
            if (reachable) {
                return ResolvedBrokerEndpoint(baseUrl = normalizedLan, isLanDirect = true)
            }
        }

        val fallback = normalizedTunnel ?: normalizedFallback
        return ResolvedBrokerEndpoint(baseUrl = fallback, isLanDirect = false)
    }

    suspend fun probeHealth(
        baseUrl: String,
        timeoutMs: Int = DEFAULT_PROBE_TIMEOUT_MS
    ): Boolean = withContext(Dispatchers.IO) {
        val healthUrl = "${baseUrl.trimEnd('/')}/health"
        var connection: HttpURLConnection? = null
        try {
            connection = (URL(healthUrl).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = timeoutMs
                readTimeout = timeoutMs
                doInput = true
                useCaches = false
                instanceFollowRedirects = false
                setRequestProperty("Accept", "application/json")
            }
            connection.responseCode == HttpURLConnection.HTTP_OK
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            false
        } finally {
            connection?.disconnect()
        }
    }

    internal fun normalizeHttpUrl(raw: String?): String? {
        val trimmed = raw?.trim().orEmpty()
        return if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
            trimmed.trimEnd('/')
        } else {
            null
        }
    }
}

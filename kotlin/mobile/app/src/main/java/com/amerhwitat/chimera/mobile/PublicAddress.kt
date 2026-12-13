package com.amerhwitat.chimera.mobile

import org.json.JSONObject
import java.net.Inet4Address
import java.net.Inet6Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.util.Collections
import java.util.Locale

data class PublicAddressResult(
    val source: String,
    val ip: String?,
    val family: String?,
    val org: String?,
    val country: String?,
    val city: String?,
    val elapsedMs: Long,
    val error: String?,
    val status: String
)

data class LocalAddressInfo(
    val interfaceName: String,
    val address: String,
    val family: String,
    val loopback: Boolean,
    val up: Boolean
)

data class PublicAddressReport(
    val chosen: PublicAddressResult?,
    val attempts: List<PublicAddressResult>,
    val local: List<LocalAddressInfo>,
    val elapsedMs: Long
)

object PublicAddress {
    val DEFAULT_ENDPOINTS: List<String> = listOf(
        "https://api.ipify.org?format=json",
        "https://api64.ipify.org?format=json",
        "https://ipinfo.io/json",
        "https://ifconfig.co/json"
    )

    private val IP_RE = Regex("^[0-9A-Fa-f:.]{3,45}$")

    fun discover(
        config: NetworkConfig,
        endpoints: List<String> = DEFAULT_ENDPOINTS,
        timeoutMs: Int = 6000,
        onAttempt: (PublicAddressResult) -> Unit = {}
    ): PublicAddressReport {
        val started = System.currentTimeMillis()
        val attempts = ArrayList<PublicAddressResult>()
        var chosen: PublicAddressResult? = null
        for (raw in endpoints.map { it.trim() }.filter { it.isNotEmpty() }.distinct()) {
            if (validateHttpsUrl(raw) != null) {
                val bad = PublicAddressResult(raw, null, null, null, null, null, 0, "endpoint must be HTTPS", "invalid")
                attempts.add(bad)
                onAttempt(bad)
                continue
            }
            val response = HttpEngine.request(raw, config, timeoutMs = timeoutMs, maxBytes = 64 * 1024)
            val parsed = if (response.ok) parse(raw, response.body) else PublicAddressResult(
                raw, null, null, null, null, null, response.elapsedMs, response.error ?: "request failed", "http-${response.status}"
            )
            val result = parsed.copy(elapsedMs = response.elapsedMs)
            attempts.add(result)
            onAttempt(result)
            if (result.ip != null) {
                chosen = result
                break
            }
        }
        return PublicAddressReport(chosen, attempts, localAddresses(), System.currentTimeMillis() - started)
    }

    fun parse(source: String, body: String): PublicAddressResult {
        val text = body.trim()
        if (text.isEmpty()) {
            return PublicAddressResult(source, null, null, null, null, null, 0, "empty response", "empty")
        }
        if (!text.startsWith("{")) {
            val candidate = text.lineSequence().firstOrNull()?.trim().orEmpty()
            return if (isIpLiteral(candidate)) {
                PublicAddressResult(source, candidate, familyOf(candidate), null, null, null, 0, null, "ok")
            } else {
                PublicAddressResult(source, null, null, null, null, null, 0, "response was not JSON or an IP address", "invalid")
            }
        }
        val obj = try {
            JSONObject(text)
        } catch (e: Exception) {
            return PublicAddressResult(source, null, null, null, null, null, 0, "invalid JSON: ${e.message ?: "parse error"}", "invalid")
        }
        val error = obj.optString("error", "")
        if (error.isNotBlank()) {
            return PublicAddressResult(source, null, null, null, null, null, 0, error, "error")
        }
        val ip = firstNonBlank(obj, "ip", "query", "address", "IPv4", "IPv6", "ip_addr")
        if (ip == null || !isIpLiteral(ip)) {
            return PublicAddressResult(source, null, null, null, null, null, 0, "no IP field in response", "no-ip")
        }
        val org = firstNonBlank(obj, "org", "asn_org", "asn", "organization", "isp")
        val country = firstNonBlank(obj, "country", "country_code", "country_name")
        val city = firstNonBlank(obj, "city", "region", "region_name")
        return PublicAddressResult(
            source = source,
            ip = ip,
            family = familyOf(ip),
            org = org,
            country = country,
            city = city,
            elapsedMs = 0,
            error = null,
            status = "ok"
        )
    }

    private fun firstNonBlank(obj: JSONObject, vararg keys: String): String? {
        for (key in keys) {
            val value = obj.optString(key, "").trim()
            if (value.isNotEmpty() && !value.equals("null", true)) return value
        }
        return null
    }

    fun isIpLiteral(value: String): Boolean {
        val v = value.trim()
        if (!IP_RE.matches(v)) return false
        if (v.count { it == ':' } > 0) return v.count { it == ':' } >= 2
        val parts = v.split('.')
        return parts.size == 4 && parts.all { p -> p.toIntOrNull()?.let { it in 0..255 } == true && p.isNotEmpty() && p.all(Char::isDigit) }
    }

    fun familyOf(value: String): String? = when {
        value.contains(':') -> "IPv6"
        value.contains('.') -> "IPv4"
        else -> null
    }

    fun localAddresses(): List<LocalAddressInfo> {
        val out = ArrayList<LocalAddressInfo>()
        try {
            val interfaces = Collections.list(NetworkInterface.getNetworkInterfaces())
            for (nic in interfaces) {
                val up = try { nic.isUp } catch (_: Exception) { false }
                for (addr in Collections.list(nic.inetAddresses)) {
                    if (addr.isAnyLocalAddress || addr.isMulticastAddress) continue
                    val family = when (addr) {
                        is Inet4Address -> "IPv4"
                        is Inet6Address -> "IPv6"
                        else -> continue
                    }
                    if (family == "IPv6" && addr.isLinkLocalAddress) continue
                    out.add(
                        LocalAddressInfo(
                            interfaceName = nic.name ?: "?",
                            address = addr.hostAddress ?: continue,
                            family = family,
                            loopback = addr.isLoopbackAddress,
                            up = up
                        )
                    )
                    if (out.size >= 24) return out
                }
            }
        } catch (_: Exception) {
        }
        return out.sortedWith(compareBy<LocalAddressInfo>({ it.family }, { it.interfaceName }, { it.address }))
    }

    fun describe(result: PublicAddressResult): String {
        if (result.ip == null) return "${hostOf(result.source)}: ${result.error ?: "failed"} (${result.elapsedMs} ms)"
        val extras = listOfNotNull(
            result.family,
            result.org?.takeIf { it.isNotBlank() },
            result.country?.takeIf { it.isNotBlank() },
            result.city?.takeIf { it.isNotBlank() }
        ).joinToString(" · ")
        return "${result.ip}${if (extras.isEmpty()) "" else " ($extras)"} via ${hostOf(result.source)} in ${result.elapsedMs} ms"
    }

    fun hostOf(url: String): String = try {
        java.net.URI(url).host ?: url
    } catch (_: Exception) {
        url
    }

    fun maskAddress(value: String): String {
        if (value.contains(':')) {
            val parts = value.split(':')
            return (parts.take(2) + "…").joinToString(":")
        }
        val parts = value.split('.')
        return if (parts.size == 4) "${parts[0]}.${parts[1]}.x.x" else value
    }

    fun normalizeForLog(value: String): String = redact(value).lowercase(Locale.US)
}

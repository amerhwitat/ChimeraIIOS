package com.amerhwitat.chimera.mobile

import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale

data class DiscoveryReport(
    val peers: List<PeerInfo>,
    val elapsedMs: Long,
    val error: String?,
    val source: String
)

object Discovery {
    fun fetch(
        url: String,
        token: String,
        config: NetworkConfig,
        timeoutMs: Int = 8000,
        allowHttp: Boolean = false
    ): DiscoveryReport {
        val target = url.trim()
        if (target.isEmpty()) return DiscoveryReport(emptyList(), 0, "discovery endpoint is not configured", target)
        val schemeError = if (allowHttp) {
            if (!target.startsWith("https://", true) && !target.startsWith("http://", true)) "discovery endpoint must be HTTPS" else null
        } else validateHttpsUrl(target)
        if (schemeError != null) return DiscoveryReport(emptyList(), 0, schemeError, target)
        val headers = LinkedHashMap<String, String>()
        if (token.isNotBlank()) headers["Authorization"] = "Bearer ${token.trim()}"
        val response = HttpEngine.request(target, config, headers = headers, timeoutMs = timeoutMs, maxBytes = 512 * 1024, allowHttp = allowHttp)
        if (!response.ok) {
            return DiscoveryReport(emptyList(), response.elapsedMs, response.error ?: "HTTP ${response.status}", target)
        }
        return try {
            DiscoveryReport(parse(response.body), response.elapsedMs, null, target)
        } catch (e: Exception) {
            DiscoveryReport(emptyList(), response.elapsedMs, "peer list parse failed: ${e.message ?: e.javaClass.simpleName}", target)
        }
    }

    fun parse(body: String): List<PeerInfo> {
        val trimmed = body.trim()
        if (trimmed.isEmpty()) return emptyList()
        val array = when {
            trimmed.startsWith("[") -> JSONArray(trimmed)
            trimmed.startsWith("{") -> {
                val obj = JSONObject(trimmed)
                obj.optJSONArray("peers") ?: obj.optJSONArray("nodes") ?: JSONArray()
            }
            else -> throw IllegalArgumentException("expected a JSON object or array")
        }
        val peers = LinkedHashMap<String, PeerInfo>()
        for (i in 0 until minOf(array.length(), 200)) {
            val item = array.optJSONObject(i) ?: continue
            val id = clean(item.optString("id", item.optString("nodeId", "")), 128)
            if (id.length < 3) continue
            val endpointRaw = clean(item.optString("endpoint", item.optString("address", "")), 256)
            val endpoint = if (endpointRaw.isEmpty()) null else sanitizeEndpoint(endpointRaw)
            val lastSeen = clean(item.optString("lastSeen", item.optString("last_seen", "")), 64).ifEmpty { null }
            val capabilities = parseCapabilities(item)
            peers[id] = PeerInfo(id, endpoint, lastSeen, capabilities)
        }
        return peers.values.sortedBy { it.id.lowercase(Locale.US) }
    }

    private fun parseCapabilities(item: JSONObject): List<String> {
        val out = LinkedHashSet<String>()
        val array = item.optJSONArray("capabilities")
        if (array != null) {
            for (i in 0 until minOf(array.length(), 16)) {
                val value = clean(array.optString(i, ""), 40)
                if (value.isNotEmpty() && value.matches(Regex("^[A-Za-z0-9._:-]{1,40}$"))) out.add(value)
            }
        } else {
            val text = clean(item.optString("capabilities", ""), 240)
            for (part in text.split(',', ' ')) {
                val value = part.trim()
                if (value.isNotEmpty() && value.matches(Regex("^[A-Za-z0-9._:-]{1,40}$"))) out.add(value)
            }
        }
        return out.toList()
    }

    fun sanitizeEndpoint(raw: String): String? {
        val value = raw.trim()
        if (value.length > 256 || value.any { it.code < 0x20 || it.code == 0x7f }) return null
        if (value.startsWith("wss://", true) || value.startsWith("https://", true)) {
            val error = if (value.startsWith("wss://", true)) validateWssUrl(value) else validateHttpsUrl(value)
            return if (error == null) value else null
        }
        if (value.startsWith("tcp://", true)) {
            val rest = value.removePrefix("tcp://").removePrefix("TCP://")
            val idx = rest.lastIndexOf(':')
            if (idx > 0) {
                val host = rest.substring(0, idx).removePrefix("[").removeSuffix("]")
                val port = rest.substring(idx + 1).toIntOrNull()
                if (host.isNotEmpty() && port != null && port in 1..65535) return value
            }
        }
        return null
    }

    private fun clean(value: String, max: Int): String =
        value.replace(Regex("[\\u0000-\\u001f\\u007f]"), "").trim().take(max)

    fun describe(report: DiscoveryReport): String {
        if (report.error != null) return "Discovery failed: ${report.error} (${report.elapsedMs} ms)"
        return "Discovered ${report.peers.size} peer(s) in ${report.elapsedMs} ms from ${PublicAddress.hostOf(report.source)}"
    }
}

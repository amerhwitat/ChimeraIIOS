package com.amerhwitat.chimera.mobile

import java.net.URI
import java.security.MessageDigest
import java.util.Locale

/**
 * Pure policy and parsing helpers. This file deliberately has no android.* imports so the
 * exact same code can be exercised by the JVM self-test before it is packaged into the APK.
 */

enum class ProbeKind { DNS, TCP, HTTPS }

data class ProbeSpec(val kind: ProbeKind, val target: String, val port: Int = 0)

data class IceServerSpec(val url: String, val username: String? = null, val credential: String? = null)

data class IceParseResult(val servers: List<IceServerSpec>, val errors: List<String>)

data class PeerInfo(
    val id: String,
    val endpoint: String?,
    val lastSeen: String?,
    val capabilities: List<String>
)

enum class ProbeFailure { NONE, DNS, TIMEOUT, REFUSED, TLS, HTTP, IO, OTHER }

data class ProbeOutcome(
    val spec: ProbeSpec,
    val ok: Boolean,
    val latencyMs: Long,
    val status: String,
    val detail: String,
    val failure: ProbeFailure = ProbeFailure.NONE,
    val viaProxy: Boolean = false
)

data class ConnectivityAssessment(val level: String, val summary: String, val details: List<String>)

private val HOST_RE = Regex("^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,253})$")
private val SHA256_RE = Regex("^[0-9a-fA-F]{64}$")
private val NODE_RE = Regex("^[A-Za-z0-9._:-]{3,128}$")

fun isSha256Hex(value: String): Boolean = SHA256_RE.matches(value.trim())

fun sha256Hex(input: ByteArray): String {
    val digest = MessageDigest.getInstance("SHA-256").digest(input)
    val out = StringBuilder(digest.size * 2)
    for (b in digest) out.append(String.format(Locale.US, "%02x", b.toInt() and 0xff))
    return out.toString()
}

fun sha256Hex(input: String): String = sha256Hex(input.toByteArray(Charsets.UTF_8))

/** Length-independent compare for user-supplied expected hashes. */
fun constantTimeEquals(a: String, b: String): Boolean {
    val x = a.trim().lowercase(Locale.US).toByteArray(Charsets.US_ASCII)
    val y = b.trim().lowercase(Locale.US).toByteArray(Charsets.US_ASCII)
    var diff = x.size xor y.size
    val n = maxOf(x.size, y.size)
    for (i in 0 until n) {
        val xb = if (i < x.size) x[i].toInt() else 0
        val yb = if (i < y.size) y[i].toInt() else 0
        diff = diff or (xb xor yb)
    }
    return diff == 0
}

private fun hasControlCharacters(value: String): Boolean =
    value.any { it.code < 0x20 || it.code == 0x7f }

private fun validateNetworkUrl(raw: String, schemes: Set<String>, label: String): String? {
    val value = raw.trim()
    if (value.isEmpty()) return "$label is required"
    if (hasControlCharacters(value)) return "$label contains control characters"
    if (value.any { it.isWhitespace() }) return "$label must not contain whitespace"
    val uri = try {
        URI(value)
    } catch (e: Exception) {
        return "$label is not a valid URI: ${e.message ?: "parse error"}"
    }
    val scheme = uri.scheme?.lowercase(Locale.US) ?: return "$label needs a scheme"
    if (scheme !in schemes) return "$label must use ${schemes.joinToString(" or ")}"
    if (!uri.userInfo.isNullOrBlank()) return "$label must not embed credentials in the URL"
    if (uri.fragment != null) return "$label must not contain a fragment"
    val host = uri.host
    if (host.isNullOrBlank()) return "$label needs a host name"
    if (uri.port == 0 || uri.port < -1 || uri.port > 65535) return "$label has an invalid port"
    if (host.length > 253 || !HOST_RE.matches(host)) return "$label has an invalid host name"
    return null
}

/** Returns null when valid, otherwise a human-readable reason. Operator signalling must be TLS. */
fun validateWssUrl(raw: String): String? = validateNetworkUrl(raw, setOf("wss"), "operator signalling URL")

/** Discovery/API endpoints must be HTTPS. */
fun validateHttpsUrl(raw: String): String? = validateNetworkUrl(raw, setOf("https"), "HTTPS endpoint")

fun normalizeWss(raw: String): String? {
    if (validateWssUrl(raw) != null) return null
    return raw.trim()
}

fun parseProbeSpecs(text: String): List<ProbeSpec> {
    val out = LinkedHashSet<ProbeSpec>()
    for (rawLine in text.lineSequence()) {
        val line = rawLine.trim()
        if (line.isEmpty() || line.startsWith("#")) continue
        val spec = when {
            line.startsWith("dns:", ignoreCase = true) -> {
                val name = line.substringAfter(':').trim()
                if (name.isEmpty() || !HOST_RE.matches(name)) null else ProbeSpec(ProbeKind.DNS, name)
            }
            line.startsWith("tcp:", ignoreCase = true) -> {
                val rest = line.substringAfter(':').trim()
                val idx = rest.lastIndexOf(':')
                if (idx <= 0) null else {
                    val host = rest.substring(0, idx).removePrefix("[").removeSuffix("]")
                    val port = rest.substring(idx + 1).toIntOrNull()
                    if (host.isEmpty() || port == null || port !in 1..65535) null
                    else ProbeSpec(ProbeKind.TCP, host, port)
                }
            }
            line.startsWith("https:", ignoreCase = true) -> {
                val target = line.substringAfter(':').trim()
                val url = if (target.startsWith("//")) "https:$target" else if (!target.startsWith("https://", true)) "https://$target" else target
                if (validateHttpsUrl(url) == null) ProbeSpec(ProbeKind.HTTPS, url) else null
            }
            else -> null
        }
        if (spec != null) out.add(spec)
    }
    return out.toList()
}

fun parseIceServers(text: String): IceParseResult {
    val servers = ArrayList<IceServerSpec>()
    val errors = ArrayList<String>()
    for (rawLine in text.lineSequence()) {
        val line = rawLine.trim()
        if (line.isEmpty() || line.startsWith("#")) continue
        val parts = line.split('|').map { it.trim() }
        val url = parts.getOrNull(0).orEmpty()
        val user = parts.getOrNull(1)?.takeIf { it.isNotEmpty() }
        val credential = parts.getOrNull(2)?.takeIf { it.isNotEmpty() }
        val scheme = url.substringBefore(':', "").lowercase(Locale.US)
        if (scheme !in setOf("stun", "stuns", "turn", "turns")) {
            errors.add("Unsupported ICE URL scheme in: ${redact(line)}")
            continue
        }
        if (url.length > 512 || url.any { it.isWhitespace() } || hasControlCharacters(url)) {
            errors.add("Invalid ICE URL: ${redact(line)}")
            continue
        }
        if (scheme == "turn" || scheme == "turns") {
            if (user.isNullOrEmpty() || credential.isNullOrEmpty()) {
                errors.add("TURN entry needs url|username|credential: ${redact(line)}")
                continue
            }
        }
        if (servers.size >= 8) {
            errors.add("At most 8 ICE servers are supported")
            break
        }
        servers.add(IceServerSpec(url, user, credential))
    }
    return IceParseResult(servers, errors)
}

fun validateApprovedNode(raw: String): String? {
    val value = raw.trim()
    if (value.isEmpty()) return "approved peer node is required"
    if (!NODE_RE.matches(value)) return "approved peer node must be 3-128 chars of A-Z a-z 0-9 . _ : -"
    return null
}

fun validateRoom(raw: String): String? {
    val value = raw.trim()
    if (value.isEmpty()) return "room is required"
    if (value.length > 96) return "room name is too long"
    if (!Regex("^[A-Za-z0-9._:-]{1,96}$").matches(value)) return "room may contain A-Z a-z 0-9 . _ : -"
    return null
}

/** Redact common credential shapes before any log line is stored or shown. */
fun redact(text: String): String {
    var value = text
    value = value.replace(Regex("(?i)\\b(authorization|proxy-authorization)\\s*[:=]\\s*([^\\r\\n]+)"), "$1: ***")
    value = value.replace(Regex("(?i)\\b(token|secret|password|passwd|credential|api[_-]?key)\\s*[=:]\\s*([^&\\s,;\\\"}]+)"), "$1=***")
    value = value.replace(Regex("(?i)\"(token|secret|password|passwd|credential|api[_-]?key)\"\\s*:\\s*\"[^\"]*\""), "\"$1\":\"***\"")
    value = value.replace(Regex("(?i)bearer\\s+[A-Za-z0-9._~+/=-]+"), "Bearer ***")
    value = value.replace(Regex("(?i)(wss?|https?)://[^/@\\s]+:[^/@\\s]+@"), "$1://***@")
    return value
}

fun assessConnectivity(outcomes: List<ProbeOutcome>): ConnectivityAssessment {
    if (outcomes.isEmpty()) {
        return ConnectivityAssessment("none", "No probes have been run.", emptyList())
    }
    val direct = outcomes.filter { !it.viaProxy }
    val viaProxy = outcomes.filter { it.viaProxy }
    fun ok(group: List<ProbeOutcome>, kind: ProbeKind) = group.count { it.ok && it.spec.kind == kind }
    fun fail(group: List<ProbeOutcome>, kind: ProbeKind) = group.count { !it.ok && it.spec.kind == kind }

    val d = ok(direct, ProbeKind.DNS)
    val dFail = fail(direct, ProbeKind.DNS)
    val t = ok(direct, ProbeKind.TCP)
    val tFail = fail(direct, ProbeKind.TCP)
    val h = ok(direct, ProbeKind.HTTPS)
    val hFail = fail(direct, ProbeKind.HTTPS)
    val p = ok(viaProxy, ProbeKind.HTTPS)
    val pFail = fail(viaProxy, ProbeKind.HTTPS)

    val details = mutableListOf<String>()
    details.add("Direct: DNS $d ok/$dFail failed, TCP $t ok/$tFail failed, HTTPS $h ok/$hFail failed")
    if (viaProxy.isNotEmpty()) details.add("Proxy: HTTPS $p ok/$pFail failed")

    val level: String
    val summary: String
    if (viaProxy.isNotEmpty()) {
        level = when {
            p > 0 && h == 0 -> "filtered-direct"
            p > 0 -> "ok"
            h > 0 -> "proxy-failing"
            else -> "blocked-or-outage"
        }
        summary = when (level) {
            "filtered-direct" -> "The direct path fails while the configured proxy path works. This is consistent with local filtering, but a second network is still required to attribute it to an ISP."
            "ok" -> "Both the direct path and the configured proxy path answered HTTPS probes."
            "proxy-failing" -> "The proxy path failed while the direct path answered. Check the proxy configuration."
            else -> "Neither the direct path nor the proxy path answered. This is consistent with an outage or broad blocking; it is not proof of either."
        }
    } else {
        level = when {
            h > 0 && hFail == 0 && dFail == 0 && tFail == 0 -> "ok"
            h > 0 && (dFail > 0 || tFail > 0) -> "partial"
            h == 0 && (dFail > 0 || tFail > 0) -> "blocked-or-outage"
            h == 0 -> "https-failing"
            else -> "partial"
        }
        summary = when (level) {
            "ok" -> "No blocking was detected by these probes."
            "partial" -> "HTTPS answered but some DNS/TCP probes failed. This can be a resolver policy, filtering, or a transient failure."
            "blocked-or-outage" -> "No HTTPS probe answered and DNS/TCP also failed. This is consistent with an outage or broad filtering, but a second network or a proxy comparison is required before calling it ISP blocking."
            "https-failing" -> "DNS/TCP answered but HTTPS failed. Inspect the individual TLS/HTTP errors below."
            else -> "The probe mix was inconclusive."
        }
    }
    return ConnectivityAssessment(level, summary, details)
}

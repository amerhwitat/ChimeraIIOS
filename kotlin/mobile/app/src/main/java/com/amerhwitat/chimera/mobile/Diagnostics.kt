package com.amerhwitat.chimera.mobile

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.DataOutputStream
import java.net.ConnectException
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.NoRouteToHostException
import java.net.Socket
import java.net.SocketTimeoutException
import java.util.Locale
import java.util.concurrent.ThreadLocalRandom

data class DnsProbeResult(
    val server: String,
    val name: String,
    val ok: Boolean,
    val rcode: Int,
    val answers: List<String>,
    val elapsedMs: Long,
    val error: String?,
    val timedOut: Boolean
)

object Diagnostics {
    val DEFAULT_PROBES: List<String> = listOf(
        "dns:example.com",
        "dns:www.wikipedia.org",
        "tcp:1.1.1.1:443",
        "tcp:8.8.8.8:53",
        "https:https://www.wikipedia.org/",
        "https:https://api.github.com/",
        "https:https://www.google.com/generate_204"
    )

    private val DNS_SERVERS = listOf("1.1.1.1", "8.8.8.8")

    fun run(
        specs: List<ProbeSpec>,
        config: NetworkConfig,
        timeoutMs: Int = 6000,
        onProgress: (ProbeOutcome) -> Unit = {}
    ): List<ProbeOutcome> {
        val outcomes = ArrayList<ProbeOutcome>()
        for (spec in specs) {
            when (spec.kind) {
                ProbeKind.DNS -> {
                    outcomes.add(systemDns(spec.target, timeoutMs).also(onProgress))
                    for (server in DNS_SERVERS) {
                        val dns = queryDns(server, spec.target, minOf(timeoutMs, 4000))
                        val outcome = ProbeOutcome(
                            spec = spec,
                            ok = dns.ok,
                            latencyMs = dns.elapsedMs,
                            status = if (dns.ok) "DNS ${dns.answers.firstOrNull() ?: "ok"}" else "DNS rcode=${dns.rcode}",
                            detail = "resolver=$server ${dns.error ?: dns.answers.joinToString(",")}",
                            failure = when {
                                dns.ok -> ProbeFailure.NONE
                                dns.timedOut -> ProbeFailure.TIMEOUT
                                dns.rcode == 3 -> ProbeFailure.DNS
                                else -> ProbeFailure.DNS
                            },
                            viaProxy = false
                        )
                        outcomes.add(outcome.also(onProgress))
                    }
                }
                ProbeKind.TCP -> {
                    val result = tcp(spec.target, spec.port, timeoutMs)
                    outcomes.add(result.also(onProgress))
                }
                ProbeKind.HTTPS -> {
                    outcomes.add(https(spec.target, config, timeoutMs).also(onProgress))
                }
            }
        }
        return outcomes
    }

    fun systemDns(name: String, timeoutMs: Int): ProbeOutcome {
        val started = System.currentTimeMillis()
        return try {
            val addresses = InetAddress.getAllByName(name)
            val text = addresses.take(6).joinToString(",") { it.hostAddress ?: "?" }
            ProbeOutcome(
                ProbeSpec(ProbeKind.DNS, name),
                ok = addresses.isNotEmpty(),
                latencyMs = System.currentTimeMillis() - started,
                status = "system DNS ok",
                detail = "resolver=system ${if (text.length > 180) text.take(180) + "…" else text}",
                failure = if (addresses.isEmpty()) ProbeFailure.DNS else ProbeFailure.NONE
            )
        } catch (e: Exception) {
            ProbeOutcome(
                ProbeSpec(ProbeKind.DNS, name),
                ok = false,
                latencyMs = System.currentTimeMillis() - started,
                status = "system DNS failed",
                detail = "resolver=system ${e.javaClass.simpleName}: ${e.message ?: "lookup failed"}",
                failure = ProbeFailure.DNS
            )
        }
    }

    fun tcp(host: String, port: Int, timeoutMs: Int): ProbeOutcome {
        val started = System.currentTimeMillis()
        return try {
            Socket().use { socket ->
                socket.connect(InetSocketAddress(host, port), timeoutMs)
                ProbeOutcome(
                    ProbeSpec(ProbeKind.TCP, host, port),
                    ok = true,
                    latencyMs = System.currentTimeMillis() - started,
                    status = "TCP connected",
                    detail = "$host:$port"
                )
            }
        } catch (e: SocketTimeoutException) {
            ProbeOutcome(ProbeSpec(ProbeKind.TCP, host, port), false, System.currentTimeMillis() - started, "TCP timeout", "$host:$port timed out", ProbeFailure.TIMEOUT)
        } catch (e: ConnectException) {
            ProbeOutcome(ProbeSpec(ProbeKind.TCP, host, port), false, System.currentTimeMillis() - started, "TCP refused", "$host:$port ${e.message ?: "refused"}", ProbeFailure.REFUSED)
        } catch (e: NoRouteToHostException) {
            ProbeOutcome(ProbeSpec(ProbeKind.TCP, host, port), false, System.currentTimeMillis() - started, "TCP no route", "$host:$port ${e.message ?: "no route"}", ProbeFailure.REFUSED)
        } catch (e: Exception) {
            ProbeOutcome(ProbeSpec(ProbeKind.TCP, host, port), false, System.currentTimeMillis() - started, "TCP error", "$host:$port ${e.javaClass.simpleName}: ${e.message ?: ""}", ProbeFailure.IO)
        }
    }

    fun https(url: String, config: NetworkConfig, timeoutMs: Int): ProbeOutcome {
        val result = HttpEngine.headOrGet(url, config, timeoutMs)
        val expected204 = url.contains("generate_204")
        val ok = if (expected204) result.status == 204 else result.status in 200..399
        val failure = when {
            ok -> ProbeFailure.NONE
            result.tlsFailure -> ProbeFailure.TLS
            result.status == 0 && result.error?.contains("timeout", true) == true -> ProbeFailure.TIMEOUT
            result.status > 0 -> ProbeFailure.HTTP
            else -> ProbeFailure.IO
        }
        val detail = buildString {
            append("HTTP ")
            append(if (result.status == 0) "no response" else result.status.toString())
            if (result.error != null) append(" · ${result.error}")
            if (result.truncated) append(" · truncated")
        }
        return ProbeOutcome(
            spec = ProbeSpec(ProbeKind.HTTPS, url),
            ok = ok,
            latencyMs = result.elapsedMs,
            status = if (ok) "HTTPS ok" else "HTTPS failed",
            detail = detail,
            failure = failure,
            viaProxy = config.proxyEnabled
        )
    }

    /**
     * Minimal RFC 1035 A-record query. It intentionally does not use the platform resolver,
     * so a poisoned or filtered system resolver can be compared with direct resolvers.
     */
    fun queryDns(server: String, name: String, timeoutMs: Int = 3000): DnsProbeResult {
        val started = System.currentTimeMillis()
        return try {
            val id = ThreadLocalRandom.current().nextInt(0, 65536)
            val query = buildQuery(id, name)
            DatagramSocket().use { socket ->
                socket.soTimeout = timeoutMs
                socket.send(DatagramPacket(query, query.size, InetAddress.getByName(server), 53))
                val buffer = ByteArray(4096)
                val packet = DatagramPacket(buffer, buffer.size)
                socket.receive(packet)
                val response = packet.data.copyOf(packet.length)
                val parsed = parseResponse(id, response)
                DnsProbeResult(
                    server = server,
                    name = name,
                    ok = parsed.rcode == 0 && parsed.addresses.isNotEmpty(),
                    rcode = parsed.rcode,
                    answers = parsed.addresses,
                    elapsedMs = System.currentTimeMillis() - started,
                    error = parsed.error,
                    timedOut = false
                )
            }
        } catch (e: SocketTimeoutException) {
            DnsProbeResult(server, name, false, -1, emptyList(), System.currentTimeMillis() - started, "timeout after ${timeoutMs}ms", true)
        } catch (e: Exception) {
            DnsProbeResult(server, name, false, -1, emptyList(), System.currentTimeMillis() - started, "${e.javaClass.simpleName}: ${e.message ?: ""}", false)
        }
    }

    private data class ParsedDns(val rcode: Int, val addresses: List<String>, val error: String?)

    private fun buildQuery(id: Int, name: String): ByteArray {
        val out = ByteArrayOutputStream()
        DataOutputStream(out).use { data ->
            data.writeShort(id)
            data.writeShort(0x0100)
            data.writeShort(1)
            data.writeShort(0)
            data.writeShort(0)
            data.writeShort(0)
            val clean = name.trim().trimEnd('.')
            for (label in clean.split('.')) {
                val bytes = label.toByteArray(Charsets.US_ASCII)
                require(bytes.size in 1..63) { "invalid DNS label" }
                data.writeByte(bytes.size)
                data.write(bytes)
            }
            data.writeByte(0)
            data.writeShort(1)
            data.writeShort(1)
        }
        return out.toByteArray()
    }

    private fun parseResponse(expectedId: Int, data: ByteArray): ParsedDns {
        if (data.size < 12) return ParsedDns(-1, emptyList(), "short DNS response")
        val input = DataInputStream(ByteArrayInputStream(data))
        val id = input.readUnsignedShort()
        if (id != expectedId) return ParsedDns(-1, emptyList(), "DNS transaction ID mismatch")
        val flags = input.readUnsignedShort()
        if (flags and 0x8000 == 0) return ParsedDns(-1, emptyList(), "DNS response bit not set")
        val rcode = flags and 0x000f
        val qd = input.readUnsignedShort()
        val an = input.readUnsignedShort()
        input.readUnsignedShort()
        input.readUnsignedShort()
        if (qd > 8 || an > 64) return ParsedDns(-1, emptyList(), "implausible DNS counts")
        repeat(qd) {
            skipName(input, data)
            input.readUnsignedShort()
            input.readUnsignedShort()
        }
        val addresses = ArrayList<String>()
        repeat(an) {
            skipName(input, data)
            val type = input.readUnsignedShort()
            input.readUnsignedShort()
            input.readInt()
            val length = input.readUnsignedShort()
            if (length < 0 || length > data.size) return ParsedDns(-1, addresses, "invalid DNS record length")
            val rdata = ByteArray(length)
            input.readFully(rdata)
            when (type) {
                1 -> if (length == 4) addresses.add(rdata.joinToString(".") { (it.toInt() and 0xff).toString() })
                28 -> if (length == 16) addresses.add(formatIpv6(rdata))
            }
        }
        return ParsedDns(rcode, addresses, if (rcode == 0 && addresses.isEmpty()) "no A/AAAA answer" else if (rcode != 0) "rcode=$rcode" else null)
    }

    private fun skipName(input: DataInputStream, data: ByteArray) {
        var guard = 0
        while (true) {
            if (guard++ > 128) throw IllegalArgumentException("DNS name compression loop")
            val len = input.readUnsignedByte()
            if (len == 0) return
            if (len and 0xC0 == 0xC0) {
                input.readUnsignedByte()
                return
            }
            if (len > 63) throw IllegalArgumentException("invalid DNS label length")
            input.skipBytes(len)
        }
    }

    private fun formatIpv6(bytes: ByteArray): String {
        val parts = (0 until 8).map { i ->
            ((bytes[i * 2].toInt() and 0xff) shl 8) or (bytes[i * 2 + 1].toInt() and 0xff)
        }
        return parts.joinToString(":") { Integer.toHexString(it) }
    }

    fun summarize(outcomes: List<ProbeOutcome>): String {
        val assessment = assessConnectivity(outcomes)
        val lines = ArrayList<String>()
        lines.add(assessment.summary)
        lines.addAll(assessment.details)
        for (o in outcomes) {
            val target = when (o.spec.kind) {
                ProbeKind.DNS -> o.spec.target
                ProbeKind.TCP -> "${o.spec.target}:${o.spec.port}"
                ProbeKind.HTTPS -> o.spec.target
            }
            lines.add(
                String.format(
                    Locale.US,
                    "%s %-5s %-6d ms  %s  %s",
                    if (o.ok) "OK  " else "FAIL",
                    o.spec.kind.name,
                    o.latencyMs,
                    target,
                    o.detail
                )
            )
        }
        return lines.joinToString("\n")
    }
}

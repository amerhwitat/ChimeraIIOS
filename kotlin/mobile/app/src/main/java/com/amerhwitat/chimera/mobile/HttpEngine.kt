package com.amerhwitat.chimera.mobile

import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.net.InetSocketAddress
import java.net.Proxy
import java.net.SocketTimeoutException
import java.net.URL
import java.util.Base64
import java.util.Locale
import javax.net.ssl.SSLException
import javax.net.ssl.SSLHandshakeException

data class NetworkConfig(
    val proxyEnabled: Boolean = false,
    val proxyType: String = "HTTP",
    val proxyHost: String = "",
    val proxyPort: Int = 0,
    val proxyUser: String = "",
    val proxyPass: String = "",
    val userAgent: String = "ChimeraIIOS-Mobile/0.4"
) {
    fun proxyProblem(): String? {
        if (!proxyEnabled) return null
        if (proxyHost.isBlank()) return "proxy host is empty"
        if (proxyPort !in 1..65535) return "proxy port must be 1-65535"
        val type = proxyType.uppercase(Locale.US)
        if (type !in setOf("HTTP", "SOCKS")) return "proxy type must be HTTP or SOCKS"
        if (type == "SOCKS" && (proxyUser.isNotEmpty() || proxyPass.isNotEmpty())) {
            return "authenticated SOCKS is not supported by this build; use an HTTP proxy for authentication"
        }
        return null
    }
}

data class HttpResult(
    val ok: Boolean,
    val status: Int,
    val body: String,
    val elapsedMs: Long,
    val error: String? = null,
    val finalUrl: String? = null,
    val truncated: Boolean = false,
    val tlsFailure: Boolean = false
)

object HttpEngine {
    fun request(
        url: String,
        config: NetworkConfig = NetworkConfig(),
        method: String = "GET",
        headers: Map<String, String> = emptyMap(),
        body: ByteArray? = null,
        timeoutMs: Int = 8000,
        maxBytes: Int = 512 * 1024,
        allowHttp: Boolean = false
    ): HttpResult {
        val started = System.currentTimeMillis()
        val scheme = try {
            URL(url).protocol.lowercase(Locale.US)
        } catch (e: Exception) {
            return HttpResult(false, 0, "", 0, "invalid URL: ${e.message}", url)
        }
        if (scheme != "https" && !(allowHttp && scheme == "http")) {
            return HttpResult(false, 0, "", 0, "refusing non-TLS URL", url)
        }
        val proxyProblem = config.proxyProblem()
        if (proxyProblem != null) {
            return HttpResult(false, 0, "", 0, proxyProblem, url)
        }
        var conn: java.net.HttpURLConnection? = null
        try {
            val u = URL(url)
            val proxy = if (config.proxyEnabled) {
                val type = if (config.proxyType.equals("SOCKS", true)) Proxy.Type.SOCKS else Proxy.Type.HTTP
                Proxy(type, InetSocketAddress(config.proxyHost.trim(), config.proxyPort))
            } else Proxy.NO_PROXY
            conn = u.openConnection(proxy) as java.net.HttpURLConnection
            conn.requestMethod = method
            conn.connectTimeout = timeoutMs
            conn.readTimeout = timeoutMs
            conn.instanceFollowRedirects = true
            conn.useCaches = false
            conn.setRequestProperty("User-Agent", config.userAgent)
            conn.setRequestProperty("Accept", "application/json, text/plain;q=0.9, */*;q=0.5")
            for ((k, v) in headers) {
                if (k.equals("Authorization", true) && v.length > 4096) continue
                conn.setRequestProperty(k, v)
            }
            if (config.proxyEnabled && config.proxyType.equals("HTTP", true) && config.proxyUser.isNotEmpty()) {
                val raw = "${config.proxyUser}:${config.proxyPass}".toByteArray(Charsets.UTF_8)
                conn.setRequestProperty("Proxy-Authorization", "Basic " + Base64.getEncoder().encodeToString(raw))
            }
            if (body != null) {
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                conn.outputStream.use { it.write(body) }
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val out = ByteArrayOutputStream()
            var truncated = false
            if (stream != null) {
                BufferedInputStream(stream).use { input ->
                    val buffer = ByteArray(16 * 1024)
                    while (true) {
                        val n = input.read(buffer)
                        if (n < 0) break
                        if (out.size() + n > maxBytes) {
                            out.write(buffer, 0, maxOf(0, maxBytes - out.size()))
                            truncated = true
                            break
                        }
                        out.write(buffer, 0, n)
                    }
                }
            }
            val text = out.toByteArray().toString(Charsets.UTF_8)
            return HttpResult(
                ok = code in 200..299,
                status = code,
                body = text,
                elapsedMs = System.currentTimeMillis() - started,
                error = if (code in 200..299) null else "HTTP $code",
                finalUrl = conn.url.toString(),
                truncated = truncated
            )
        } catch (e: SocketTimeoutException) {
            return HttpResult(false, 0, "", System.currentTimeMillis() - started, "timeout after ${timeoutMs}ms", url)
        } catch (e: SSLHandshakeException) {
            return HttpResult(false, 0, "", System.currentTimeMillis() - started, "TLS handshake failed: ${e.message ?: e.javaClass.simpleName}", url, tlsFailure = true)
        } catch (e: SSLException) {
            return HttpResult(false, 0, "", System.currentTimeMillis() - started, "TLS failure: ${e.message ?: e.javaClass.simpleName}", url, tlsFailure = true)
        } catch (e: Exception) {
            val message = e.message ?: e.javaClass.simpleName
            val tls = message.contains("certificate", true) || message.contains("SSL", true) || message.contains("TLS", true)
            return HttpResult(false, 0, "", System.currentTimeMillis() - started, "${e.javaClass.simpleName}: $message", url, tlsFailure = tls)
        } finally {
            try { conn?.disconnect() } catch (_: Exception) { }
        }
    }

    fun headOrGet(
        url: String,
        config: NetworkConfig,
        timeoutMs: Int = 6000
    ): HttpResult {
        val head = request(url, config, method = "HEAD", timeoutMs = timeoutMs, maxBytes = 1024)
        if (head.status in 405..499) {
            return request(url, config, method = "GET", timeoutMs = timeoutMs, maxBytes = 4096)
        }
        return head
    }
}

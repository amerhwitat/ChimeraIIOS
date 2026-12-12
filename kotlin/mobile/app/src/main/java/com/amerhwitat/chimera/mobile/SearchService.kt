package com.amerhwitat.chimera.mobile

import org.json.JSONArray
import org.json.JSONObject
import java.net.URLEncoder
import java.util.Locale

data class SearchHit(val title: String, val url: String, val snippet: String)

data class SearchReport(
    val provider: String,
    val query: String,
    val hits: List<SearchHit>,
    val elapsedMs: Long,
    val error: String?
)

object SearchService {
    const val PROVIDER_DUCKDUCKGO = "DuckDuckGo"
    const val PROVIDER_WIKIPEDIA = "Wikipedia"
    val PROVIDERS = listOf(PROVIDER_DUCKDUCKGO, PROVIDER_WIKIPEDIA)

    fun search(query: String, provider: String, config: NetworkConfig, timeoutMs: Int = 8000): SearchReport {
        val q = query.trim()
        val started = System.currentTimeMillis()
        if (q.isEmpty()) return SearchReport(provider, q, emptyList(), 0, "query is empty")
        if (q.length > 256) return SearchReport(provider, q, emptyList(), 0, "query is longer than 256 characters")
        val encoded = URLEncoder.encode(q, "UTF-8")
        val url = when (provider) {
            PROVIDER_WIKIPEDIA -> "https://en.wikipedia.org/w/api.php?action=opensearch&limit=10&namespace=0&format=json&search=$encoded"
            else -> "https://api.duckduckgo.com/?q=$encoded&format=json&no_html=1&skip_disambig=1"
        }
        val response = HttpEngine.request(url, config, timeoutMs = timeoutMs, maxBytes = 512 * 1024)
        if (!response.ok) {
            return SearchReport(provider, q, emptyList(), response.elapsedMs, response.error ?: "HTTP ${response.status}")
        }
        val hits = try {
            if (provider == PROVIDER_WIKIPEDIA) parseWikipedia(response.body) else parseDuckDuckGo(response.body)
        } catch (e: Exception) {
            return SearchReport(provider, q, emptyList(), response.elapsedMs, "response parse failed: ${e.message ?: e.javaClass.simpleName}")
        }
        return SearchReport(
            provider = provider,
            query = q,
            hits = hits,
            elapsedMs = System.currentTimeMillis() - started,
            error = if (hits.isEmpty()) "no results" else null
        )
    }

    fun parseDuckDuckGo(body: String): List<SearchHit> {
        val root = JSONObject(body)
        val hits = LinkedHashMap<String, SearchHit>()
        fun add(title: String?, url: String?, snippet: String?) {
            val cleanUrl = url?.trim().orEmpty()
            if (!cleanUrl.startsWith("https://", true)) return
            if (hits.size >= 14) return
            val cleanTitle = (title ?: "").trim().ifEmpty { cleanUrl }
            val cleanSnippet = (snippet ?: "").trim()
            if (cleanTitle.length > 200 || cleanSnippet.length > 600) return
            if (hits.containsKey(cleanUrl)) return
            hits[cleanUrl] = SearchHit(cleanTitle, cleanUrl, cleanSnippet)
        }
        add(root.optString("Heading", "DuckDuckGo"), root.optString("AbstractURL", ""), root.optString("AbstractText", ""))
        root.optJSONArray("Results")?.let { array ->
            for (i in 0 until array.length()) {
                val item = array.optJSONObject(i) ?: continue
                add(item.optString("Text", ""), item.optString("FirstURL", ""), item.optString("Text", ""))
            }
        }
        fun walk(array: JSONArray?) {
            if (array == null) return
            for (i in 0 until array.length()) {
                val item = array.optJSONObject(i) ?: continue
                val inner = item.optJSONArray("Topics")
                if (inner != null) {
                    walk(inner)
                } else {
                    add(item.optString("Text", ""), item.optString("FirstURL", ""), item.optString("Text", ""))
                }
            }
        }
        walk(root.optJSONArray("RelatedTopics"))
        return hits.values.toList()
    }

    fun parseWikipedia(body: String): List<SearchHit> {
        val root = JSONArray(body)
        if (root.length() < 4) return emptyList()
        val titles = root.optJSONArray(1) ?: JSONArray()
        val snippets = root.optJSONArray(2) ?: JSONArray()
        val urls = root.optJSONArray(3) ?: JSONArray()
        val hits = ArrayList<SearchHit>()
        for (i in 0 until minOf(titles.length(), urls.length(), 12)) {
            val url = urls.optString(i, "")
            if (!url.startsWith("https://", true)) continue
            val title = titles.optString(i, url).trim().ifEmpty { url }
            val snippet = snippets.optString(i, "").trim()
            if (title.length > 200 || snippet.length > 600) continue
            hits.add(SearchHit(title, url, snippet))
        }
        return hits
    }

    fun describe(report: SearchReport): String {
        if (report.error != null && report.hits.isEmpty()) {
            return "${report.provider}: ${report.error} (${report.elapsedMs} ms)"
        }
        return "${report.provider}: ${report.hits.size} result(s) for \"${report.query}\" in ${report.elapsedMs} ms"
    }

    fun normalizeProvider(value: String): String =
        PROVIDERS.firstOrNull { it.equals(value.trim(), true) } ?: PROVIDER_DUCKDUCKGO

    fun hostOf(url: String): String = try {
        java.net.URI(url).host ?: url
    } catch (_: Exception) {
        url
    }

    fun snippetOneLine(snippet: String, max: Int = 180): String =
        redact(snippet.replace(Regex("\\s+"), " ").trim()).take(max).ifEmpty { "(no description)" }

    fun providerLabel(value: String): String = normalizeProvider(value).lowercase(Locale.US)
}

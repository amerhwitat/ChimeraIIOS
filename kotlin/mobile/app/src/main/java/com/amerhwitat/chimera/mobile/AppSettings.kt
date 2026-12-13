package com.amerhwitat.chimera.mobile

import android.content.Context

/**
 * SharedPreferences persistence for [SettingsSnapshot]. The only android.* dependency in the
 * settings layer lives here, which keeps [SettingsSnapshot] unit-testable on the JVM.
 */
class AppSettings(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("chimera_mobile", Context.MODE_PRIVATE)

    fun load(): SettingsSnapshot = SettingsSnapshot(
        publicIpEndpoints = prefs.getString(KEY_PUBLIC_IP_ENDPOINTS, PublicAddress.DEFAULT_ENDPOINTS.joinToString("\n")) ?: "",
        proxyEnabled = prefs.getBoolean(KEY_PROXY_ENABLED, false),
        proxyType = prefs.getString(KEY_PROXY_TYPE, "HTTP") ?: "HTTP",
        proxyHost = prefs.getString(KEY_PROXY_HOST, "") ?: "",
        proxyPort = prefs.getString(KEY_PROXY_PORT, "8080") ?: "8080",
        proxyUser = prefs.getString(KEY_PROXY_USER, "") ?: "",
        proxyPass = prefs.getString(KEY_PROXY_PASS, "") ?: "",
        probes = prefs.getString(KEY_PROBES, Diagnostics.DEFAULT_PROBES.joinToString("\n")) ?: "",
        searchProvider = prefs.getString(KEY_SEARCH_PROVIDER, SearchService.PROVIDER_DUCKDUCKGO) ?: SearchService.PROVIDER_DUCKDUCKGO,
        discoveryEnabled = prefs.getBoolean(KEY_DISCOVERY_ENABLED, false),
        discoveryUrl = prefs.getString(KEY_DISCOVERY_URL, "") ?: "",
        discoveryToken = prefs.getString(KEY_DISCOVERY_TOKEN, "") ?: "",
        operatorUrl = prefs.getString(KEY_OPERATOR_URL, "") ?: "",
        approvedNode = prefs.getString(KEY_APPROVED_NODE, "") ?: "",
        room = prefs.getString(KEY_ROOM, VoicePolicy.DEFAULT_ROOM) ?: VoicePolicy.DEFAULT_ROOM,
        displayName = prefs.getString(KEY_DISPLAY_NAME, "Koronos Mobile") ?: "Koronos Mobile",
        iceText = prefs.getString(KEY_ICE, "stun:stun.l.google.com:19302") ?: "stun:stun.l.google.com:19302",
        verboseLog = prefs.getBoolean(KEY_VERBOSE_LOG, true),
        autoDiscoverOnLaunch = prefs.getBoolean(KEY_AUTO_DISCOVER, false)
    )

    fun save(snapshot: SettingsSnapshot) {
        prefs.edit()
            .putString(KEY_PUBLIC_IP_ENDPOINTS, snapshot.publicIpEndpoints)
            .putBoolean(KEY_PROXY_ENABLED, snapshot.proxyEnabled)
            .putString(KEY_PROXY_TYPE, snapshot.proxyType)
            .putString(KEY_PROXY_HOST, snapshot.proxyHost)
            .putString(KEY_PROXY_PORT, snapshot.proxyPort)
            .putString(KEY_PROXY_USER, snapshot.proxyUser)
            .putString(KEY_PROXY_PASS, snapshot.proxyPass)
            .putString(KEY_PROBES, snapshot.probes)
            .putString(KEY_SEARCH_PROVIDER, snapshot.searchProvider)
            .putBoolean(KEY_DISCOVERY_ENABLED, snapshot.discoveryEnabled)
            .putString(KEY_DISCOVERY_URL, snapshot.discoveryUrl)
            .putString(KEY_DISCOVERY_TOKEN, snapshot.discoveryToken)
            .putString(KEY_OPERATOR_URL, snapshot.operatorUrl)
            .putString(KEY_APPROVED_NODE, snapshot.approvedNode)
            .putString(KEY_ROOM, snapshot.room)
            .putString(KEY_DISPLAY_NAME, snapshot.displayName)
            .putString(KEY_ICE, snapshot.iceText)
            .putBoolean(KEY_VERBOSE_LOG, snapshot.verboseLog)
            .putBoolean(KEY_AUTO_DISCOVER, snapshot.autoDiscoverOnLaunch)
            .apply()
    }

    fun reset() {
        prefs.edit().clear().apply()
    }

    private companion object {
        const val KEY_PUBLIC_IP_ENDPOINTS = "public_ip_endpoints"
        const val KEY_PROXY_ENABLED = "proxy_enabled"
        const val KEY_PROXY_TYPE = "proxy_type"
        const val KEY_PROXY_HOST = "proxy_host"
        const val KEY_PROXY_PORT = "proxy_port"
        const val KEY_PROXY_USER = "proxy_user"
        const val KEY_PROXY_PASS = "proxy_pass"
        const val KEY_PROBES = "probes"
        const val KEY_SEARCH_PROVIDER = "search_provider"
        const val KEY_DISCOVERY_ENABLED = "discovery_enabled"
        const val KEY_DISCOVERY_URL = "discovery_url"
        const val KEY_DISCOVERY_TOKEN = "discovery_token"
        const val KEY_OPERATOR_URL = "operator_url"
        const val KEY_APPROVED_NODE = "approved_node"
        const val KEY_ROOM = "room"
        const val KEY_DISPLAY_NAME = "display_name"
        const val KEY_ICE = "ice_text"
        const val KEY_VERBOSE_LOG = "verbose_log"
        const val KEY_AUTO_DISCOVER = "auto_discover"
    }
}

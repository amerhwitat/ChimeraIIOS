package com.amerhwitat.chimera.mobile

/**
 * Plain settings value object. Kept free of android.* imports so the JVM self-test can validate
 * the same defaults and validation rules that the Activity uses.
 */
data class SettingsSnapshot(
    val publicIpEndpoints: String = PublicAddress.DEFAULT_ENDPOINTS.joinToString("\n"),
    val proxyEnabled: Boolean = false,
    val proxyType: String = "HTTP",
    val proxyHost: String = "",
    val proxyPort: String = "8080",
    val proxyUser: String = "",
    val proxyPass: String = "",
    val probes: String = Diagnostics.DEFAULT_PROBES.joinToString("\n"),
    val searchProvider: String = SearchService.PROVIDER_DUCKDUCKGO,
    val discoveryEnabled: Boolean = false,
    val discoveryUrl: String = "",
    val discoveryToken: String = "",
    val operatorUrl: String = "",
    val approvedNode: String = "",
    val room: String = VoicePolicy.DEFAULT_ROOM,
    val displayName: String = "Koronos Mobile",
    val iceText: String = "stun:stun.l.google.com:19302",
    val verboseLog: Boolean = true,
    val autoDiscoverOnLaunch: Boolean = false
) {
    fun networkConfig(): NetworkConfig = NetworkConfig(
        proxyEnabled = proxyEnabled,
        proxyType = proxyType,
        proxyHost = proxyHost.trim(),
        proxyPort = proxyPort.trim().toIntOrNull() ?: 0,
        proxyUser = proxyUser,
        proxyPass = proxyPass
    )

    fun endpointList(): List<String> =
        publicIpEndpoints.lineSequence().map { it.trim() }.filter { it.isNotEmpty() }.distinct().toList()

    fun probeList(): List<ProbeSpec> = parseProbeSpecs(probes)

    fun problems(): List<String> {
        val out = ArrayList<String>()
        if (endpointList().isEmpty()) out.add("At least one public-IP endpoint is required")
        for (endpoint in endpointList()) {
            validateHttpsUrl(endpoint)?.let { out.add(it) }
        }
        proxyProblem()?.let { out.add(it) }
        if (probeList().isEmpty()) out.add("At least one probe is required")
        if (discoveryEnabled) validateHttpsUrl(discoveryUrl)?.let { out.add(it) }
        return out
    }

    fun proxyProblem(): String? = networkConfig().proxyProblem()
}

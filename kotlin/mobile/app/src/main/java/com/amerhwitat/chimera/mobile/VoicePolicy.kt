package com.amerhwitat.chimera.mobile

import org.json.JSONArray
import org.json.JSONObject

data class VoiceConfig(
    val operatorUrl: String,
    val approvedNode: String,
    val room: String,
    val displayName: String,
    val ice: List<IceServerSpec>
)

sealed class VoiceValidation {
    data class Ok(val config: VoiceConfig) : VoiceValidation()
    data class Invalid(val errors: List<String>) : VoiceValidation()
}

object VoicePolicy {
    const val DEFAULT_ROOM = "lobby"
    const val DEFAULT_ICE = "stun:stun.l.google.com:19302\nturns:turn.example.invalid:5349?transport=tcp|user|credential"

    fun validate(
        operatorUrl: String,
        approvedNode: String,
        room: String,
        displayName: String,
        iceText: String
    ): VoiceValidation {
        val errors = ArrayList<String>()
        validateWssUrl(operatorUrl)?.let { errors.add(it) }
        validateApprovedNode(approvedNode)?.let { errors.add(it) }
        val cleanRoom = room.trim().ifEmpty { DEFAULT_ROOM }
        validateRoom(cleanRoom)?.let { errors.add(it) }
        val cleanName = displayName.replace(Regex("[\\u0000-\\u001f\\u007f]"), "").trim().ifEmpty { "Koronos Mobile" }
        if (cleanName.length > 64) errors.add("display name is longer than 64 characters")
        val ice = parseIceServers(iceText)
        errors.addAll(ice.errors)
        if (ice.servers.isEmpty()) errors.add("at least one STUN or TURN server is required")
        if (errors.isNotEmpty()) return VoiceValidation.Invalid(errors)
        return VoiceValidation.Ok(
            VoiceConfig(
                operatorUrl = operatorUrl.trim(),
                approvedNode = approvedNode.trim(),
                room = cleanRoom,
                displayName = cleanName,
                ice = ice.servers
            )
        )
    }

    fun requireConfigured(operatorUrl: String, approvedNode: String, iceText: String): List<String> {
        val errors = ArrayList<String>()
        validateWssUrl(operatorUrl)?.let { errors.add(it) }
        validateApprovedNode(approvedNode)?.let { errors.add(it) }
        val ice = parseIceServers(iceText)
        errors.addAll(ice.errors)
        if (ice.servers.isEmpty()) errors.add("ICE servers are empty")
        return errors
    }

    fun toJsConfigJson(config: VoiceConfig): String {
        val root = JSONObject()
        root.put("operatorUrl", config.operatorUrl)
        root.put("approvedNode", config.approvedNode)
        root.put("room", config.room)
        root.put("displayName", config.displayName)
        val ice = JSONArray()
        for (server in config.ice) {
            val item = JSONObject()
            item.put("urls", JSONArray().put(server.url))
            if (!server.username.isNullOrEmpty()) item.put("username", server.username)
            if (!server.credential.isNullOrEmpty()) item.put("credential", server.credential)
            ice.put(item)
        }
        root.put("iceServers", ice)
        root.put("iceTransportPolicy", "all")
        root.put("bundlePolicy", "max-bundle")
        return root.toString()
    }

    fun maskedSummary(config: VoiceConfig): String {
        val host = try { java.net.URI(config.operatorUrl).host ?: "?" } catch (_: Exception) { "?" }
        val iceKinds = config.ice.map { it.url.substringBefore(':').lowercase() }.distinct().joinToString(",")
        return "operator=$host · node=${config.approvedNode} · room=${config.room} · ice=$iceKinds (${config.ice.size})"
    }

    fun iceCount(iceText: String): Int = parseIceServers(iceText).servers.size
}

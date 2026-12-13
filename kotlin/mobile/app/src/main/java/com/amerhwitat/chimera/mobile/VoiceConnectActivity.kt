package com.amerhwitat.chimera.mobile

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

/**
 * Owner-confirmed VoiceConnect surface.
 *
 * The operator URL must already have passed VoicePolicy.validate() in MainActivity. This activity
 * never starts the operator connection on creation: the user must tap Connect, and the page itself
 * is loaded with a fake operator URL in self-test mode. A peer whose announced node id does not
 * match approvedNode is rejected by the page before any media is added.
 */
class VoiceConnectActivity : Activity() {
    private lateinit var webView: WebView
    private lateinit var status: TextView
    private lateinit var logView: TextView
    private lateinit var logScroll: ScrollView
    private lateinit var connectButton: Button
    private lateinit var config: VoiceConfig
    private var selfTest = false
    private var confirmed = false
    private var pendingConnect = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val configJson = intent.getStringExtra(EXTRA_CONFIG_JSON).orEmpty()
        selfTest = intent.getBooleanExtra(EXTRA_SELF_TEST, false)
        confirmed = intent.getBooleanExtra(EXTRA_CONFIRMED, false)
        config = try {
            parseConfig(configJson)
        } catch (e: Exception) {
            finishWithError("Invalid VoiceConnect configuration: ${e.message ?: "parse error"}")
            return
        }
        buildUi()
        loadPage()
        val errors = if (selfTest) emptyList() else validateOperator()
        if (errors.isNotEmpty()) {
            status.text = "Blocked:\n" + errors.joinToString("\n") { "• $it" }
            connectButton.isEnabled = false
            LogBus.add("VOICE", "blocked: ${errors.joinToString("; ")}")
        } else {
            status.text = if (selfTest) {
                "Self-test mode. Tap Run self-test. No operator is contacted and the microphone is not used."
            } else {
                "Confirmed configuration. Tap Connect to start; nothing is automatic."
            }
        }
        if (selfTest) {
            connectButton.visibility = View.GONE
        }
    }

    override fun onStop() {
        try { webView.evaluateJavascript("VC.stop('activity-stop')", null) } catch (_: Exception) { }
        super.onStop()
    }

    override fun onDestroy() {
        try {
            webView.removeJavascriptInterface("AndroidBridge")
            webView.loadUrl("about:blank")
            webView.destroy()
        } catch (_: Exception) { }
        super.onDestroy()
    }

    private fun buildUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(BG)
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        val title = TextView(this).apply {
            text = if (selfTest) "VoiceConnect · WebRTC self-test" else "VoiceConnect · operator"
            textSize = 19f
            setTextColor(TEXT)
            typeface = Typeface.DEFAULT_BOLD
        }
        val summary = TextView(this).apply {
            text = if (selfTest) {
                "Two local RTCPeerConnections + DataChannel. No wss:// operator, no microphone."
            } else {
                "operator=${safeHost(config.operatorUrl)} · approved node=${config.approvedNode} · room=${config.room} · ice=${config.ice.size}"
            }
            textSize = 11f
            setTextColor(MUTED)
            setPadding(0, dp(2), 0, dp(6))
        }
        status = TextView(this).apply {
            text = "Loading WebRTC page…"
            textSize = 12f
            setTextColor(ACCENT)
            setTextIsSelectable(true)
        }
        webView = WebView(this).apply {
            setBackgroundColor(BG)
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mediaPlaybackRequiresUserGesture = false
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            settings.userAgentString = settings.userAgentString + " ChimeraKoronos/0.4"
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                    val url = request?.url?.toString() ?: return true
                    if (url.startsWith("https://localhost/", true)) return false
                    LogBus.add("VOICE", "blocked navigation to ${PublicAddress.hostOf(url)}")
                    return true
                }
            }
            webChromeClient = object : WebChromeClient() {
                override fun onPermissionRequest(request: PermissionRequest?) {
                    if (request == null) return
                    val resources = request.resources
                    val wantsAudio = resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)
                    val wantsVideo = resources.contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE)
                    val audioOk = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                    val videoOk = checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
                    if ((wantsAudio && !audioOk) || (wantsVideo && !videoOk)) {
                        request.deny()
                        LogBus.add("VOICE", "WebRTC media permission denied by Android")
                        return
                    }
                    val granted = resources.filter {
                        it == PermissionRequest.RESOURCE_AUDIO_CAPTURE || it == PermissionRequest.RESOURCE_VIDEO_CAPTURE
                    }.toTypedArray()
                    if (granted.isEmpty()) request.deny() else request.grant(granted)
                }
            }
        }
        val webHolder = FrameLayout(this).apply {
            addView(webView, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            background = rounded(INPUT, 10f, BORDER)
        }
        logView = TextView(this).apply {
            text = if (selfTest) "Self-test has not run." else "No operator connection has started."
            textSize = 10f
            setTextColor(MUTED)
            typeface = Typeface.MONOSPACE
            setTextIsSelectable(true)
        }
        logScroll = ScrollView(this).apply {
            addView(logView)
            background = rounded(INPUT, 10f, BORDER)
            setPadding(dp(8), dp(6), dp(8), dp(6))
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(104))
        }
        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(8), 0, 0)
        }
        val selfTestButton = actionButton("Run self-test") { runSelfTest() }
        connectButton = actionButton("Connect") { requestConnect() }
        val disconnectButton = actionButton("Disconnect") { disconnect() }
        val closeButton = actionButton("Close") { finish() }
        for (b in listOf(selfTestButton, connectButton, disconnectButton, closeButton)) {
            actions.addView(b, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(5) })
        }
        root.addView(title)
        root.addView(summary)
        root.addView(status, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { bottomMargin = dp(6) })
        root.addView(webHolder, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        root.addView(logScroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(104)).apply { topMargin = dp(8) })
        root.addView(actions, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        setContentView(root)
    }

    private fun loadPage() {
        val html = try {
            assets.open("voiceconnect.html").bufferedReader(Charsets.UTF_8).use { it.readText() }
        } catch (e: Exception) {
            finishWithError("VoiceConnect page missing: ${e.message}")
            return
        }
        val json = VoicePolicy.toJsConfigJson(config).replace("</", "<\\/")
        val page = html.replace("__VC_CONFIG_JSON__", json)
        webView.addJavascriptInterface(Bridge(), "AndroidBridge")
        webView.loadDataWithBaseURL("https://localhost/", page, "text/html", "UTF-8", null)
    }

    private fun runSelfTest() {
        status.text = "Running local WebRTC self-test…"
        appendLog("self-test requested")
        webView.evaluateJavascript("VC.selfTest()", null)
    }

    private fun requestConnect() {
        if (selfTest) return
        val errors = validateOperator()
        if (errors.isNotEmpty()) {
            status.text = "Blocked:\n" + errors.joinToString("\n") { "• $it" }
            return
        }
        if (!confirmed) {
            AlertDialog.Builder(this)
                .setTitle("Start this operator connection?")
                .setMessage("Operator: ${config.operatorUrl}\nApproved node: ${config.approvedNode}\nRoom: ${config.room}\n\nThis opens a real RTCPeerConnection and may use the microphone after Android permission is granted.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Connect") { _, _ ->
                    confirmed = true
                    ensureMicThenConnect()
                }
                .show()
        } else {
            ensureMicThenConnect()
        }
    }

    private fun ensureMicThenConnect() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            startOperator()
            return
        }
        pendingConnect = true
        status.text = "Requesting microphone permission…"
        requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), REQ_MIC)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQ_MIC) {
            val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
            if (granted && pendingConnect) {
                pendingConnect = false
                startOperator()
            } else {
                pendingConnect = false
                status.text = "Microphone permission was not granted. VoiceConnect can still run the local DataChannel self-test."
                LogBus.add("VOICE", "microphone permission denied")
            }
        }
    }

    private fun startOperator() {
        appendLog("operator start requested by user")
        status.text = "Opening operator WebSocket…"
        webView.evaluateJavascript("VC.startOperator()", null)
    }

    private fun disconnect() {
        webView.evaluateJavascript("VC.stop('user')", null)
        status.text = "Disconnected. Nothing is connected."
        appendLog("disconnected by user")
    }

    private fun validateOperator(): List<String> {
        val errors = ArrayList<String>()
        validateWssUrl(config.operatorUrl)?.let { errors.add(it) }
        validateApprovedNode(config.approvedNode)?.let { errors.add(it) }
        if (config.ice.isEmpty()) errors.add("at least one STUN/TURN server is required")
        if (config.room.isBlank()) errors.add("room is required")
        return errors
    }

    private fun parseConfig(json: String): VoiceConfig {
        val root = JSONObject(json)
        val operator = root.getString("operatorUrl")
        val node = root.getString("approvedNode")
        val room = root.optString("room", VoicePolicy.DEFAULT_ROOM)
        val name = root.optString("displayName", "Koronos Mobile")
        val ice = ArrayList<IceServerSpec>()
        val array: JSONArray = root.getJSONArray("iceServers")
        for (i in 0 until array.length()) {
            val item = array.getJSONObject(i)
            val urls = item.optJSONArray("urls")
            val url = when {
                urls != null && urls.length() > 0 -> urls.optString(0, "")
                else -> item.optString("url", "")
            }
            if (url.isNotBlank()) {
                ice.add(
                    IceServerSpec(
                        url = url,
                        username = item.optString("username", "").ifBlank { null },
                        credential = item.optString("credential", "").ifBlank { null }
                    )
                )
            }
        }
        return VoiceConfig(operator, node, room, name, ice)
    }

    private fun appendLog(message: String) {
        val line = redact(message)
        logView.append("\n$line")
        if (logView.lineCount > 80) {
            logView.text = logView.text.toString().split('\n').takeLast(60).joinToString("\n")
        }
        logScroll.post { logScroll.fullScroll(View.FOCUS_DOWN) }
        LogBus.add("VOICE", line)
    }

    private fun finishWithError(message: String) {
        LogBus.add("VOICE", "error: $message")
        AlertDialog.Builder(this)
            .setTitle("VoiceConnect unavailable")
            .setMessage(message)
            .setPositiveButton("Close") { _, _ -> finish() }
            .setOnCancelListener { finish() }
            .show()
    }

    private fun actionButton(label: String, action: () -> Unit): Button = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 11f
        minHeight = dp(40)
        setTextColor(BG)
        background = rounded(ACCENT, 9f, ACCENT)
        setOnClickListener { action() }
    }

    private fun rounded(fill: Int, radiusDp: Float, stroke: Int): GradientDrawable = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = radiusDp * resources.displayMetrics.density
        if (stroke != Color.TRANSPARENT) setStroke(dp(1), stroke)
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun safeHost(url: String): String = try {
        java.net.URI(url).host ?: "?"
    } catch (_: Exception) {
        "?"
    }

    private inner class Bridge {
        @JavascriptInterface
        fun status(state: String) {
            runOnUiThread {
                status.text = redact(state).take(500)
                LogBus.add("VOICE", "state: $state")
            }
        }

        @JavascriptInterface
        fun log(message: String) {
            runOnUiThread { appendLog(message) }
        }

        @JavascriptInterface
        fun selfTest(ok: Boolean, detail: String) {
            runOnUiThread {
                status.text = if (ok) "Self-test passed: $detail" else "Self-test failed: $detail"
                appendLog(if (ok) "SELF-TEST PASS: $detail" else "SELF-TEST FAIL: $detail")
            }
        }

        @JavascriptInterface
        fun peerRejected(reason: String) {
            runOnUiThread {
                status.text = "Peer rejected: $reason"
                appendLog("peer rejected: $reason")
            }
        }
    }

    companion object {
        const val EXTRA_CONFIG_JSON = "voice_config_json"
        const val EXTRA_SELF_TEST = "voice_self_test"
        const val EXTRA_CONFIRMED = "voice_confirmed"
        private const val REQ_MIC = 71
        private const val BG = 0xFF0B1220.toInt()
        private const val INPUT = 0xFF0E1626.toInt()
        private const val BORDER = 0xFF22304A.toInt()
        private const val TEXT = 0xFFE6EDF7.toInt()
        private const val MUTED = 0xFF9AA9C0.toInt()
        private const val ACCENT = 0xFF55D6FF.toInt()
    }
}

package com.amerhwitat.chimera.mobile

import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private lateinit var store: AppSettings
    private var snapshot = SettingsSnapshot()
    private val io = Executors.newFixedThreadPool(3)
    private val ui = Handler(Looper.getMainLooper())
    private var busy = false

    private lateinit var content: FrameLayout
    private lateinit var tabRow: LinearLayout
    private lateinit var statusText: TextView
    private lateinit var progress: ProgressBar
    private lateinit var homeStatus: TextView
    private lateinit var homeLog: TextView
    private lateinit var homeLogScroll: ScrollView
    private lateinit var networkResult: TextView
    private lateinit var diagResult: TextView
    private lateinit var diagProbes: EditText
    private lateinit var searchQuery: EditText
    private lateinit var searchProvider: Spinner
    private lateinit var searchStatus: TextView
    private lateinit var searchResults: LinearLayout
    private lateinit var peersStatus: TextView
    private lateinit var peersList: LinearLayout
    private lateinit var voiceStatus: TextView

    private lateinit var etEndpoints: EditText
    private lateinit var cbProxy: CheckBox
    private lateinit var spProxyType: Spinner
    private lateinit var etProxyHost: EditText
    private lateinit var etProxyPort: EditText
    private lateinit var etProxyUser: EditText
    private lateinit var etProxyPass: EditText
    private lateinit var etSettingsProbes: EditText
    private lateinit var cbDiscovery: CheckBox
    private lateinit var etDiscoveryUrl: EditText
    private lateinit var etDiscoveryToken: EditText
    private lateinit var etOperatorUrl: EditText
    private lateinit var etApprovedNode: EditText
    private lateinit var etRoom: EditText
    private lateinit var etDisplayName: EditText
    private lateinit var etIce: EditText
    private lateinit var cbVerbose: CheckBox
    private lateinit var cbAutoDiscover: CheckBox

    private val tabViews = LinkedHashMap<String, View>()
    private val tabButtons = LinkedHashMap<String, Button>()

    private val logListener: (String) -> Unit = { line ->
        ui.post {
            if (snapshot.verboseLog) refreshHomeLog()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = AppSettings(this)
        snapshot = store.load()
        buildUi()
        LogBus.subscribe(logListener)
        LogBus.add("APP", "Chimera II OS mobile ${BuildConfigInfo.VERSION_NAME} started; no network action is automatic")
        refreshHomeLog()
        refreshSummaries()
        updateTabsEnabled()
        if (snapshot.autoDiscoverOnLaunch) {
            selectTab("Network")
            discoverPublicAddress()
        }
    }

    override fun onDestroy() {
        LogBus.unsubscribe(logListener)
        io.shutdownNow()
        super.onDestroy()
    }

    // ---------------------------------------------------------------- layout

    private fun buildUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(BG)
        }
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(8))
            setBackgroundColor(PANEL)
        }
        val title = text("Chimera II OS · Koronos Mobile", 20f, TEXT, true)
        val subtitle = text("on-device network console · ${BuildConfigInfo.VERSION_NAME}", 12f, MUTED, false)
        statusText = text("Idle. No request has been sent.", 12f, ACCENT, false)
        progress = ProgressBar(this).apply {
            visibility = View.GONE
            indeterminateTintList = android.content.res.ColorStateList.valueOf(ACCENT)
        }
        val statusRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            addView(statusText, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            addView(progress, LinearLayout.LayoutParams(dp(28), dp(28)))
        }
        header.addView(title)
        header.addView(subtitle)
        header.addView(statusRow, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(4) })

        val tabScroll = HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            setBackgroundColor(PANEL)
        }
        tabRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(dp(10), dp(2), dp(10), dp(8))
        }
        tabScroll.addView(tabRow, ViewGroup.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        content = FrameLayout(this)
        root.addView(header, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(tabScroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(content, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        setContentView(root)

        addTab("Home", buildHome())
        addTab("Network", buildNetwork())
        addTab("Diagnose", buildDiagnostics())
        addTab("Search", buildSearch())
        addTab("Peers", buildPeers())
        addTab("Voice", buildVoice())
        addTab("Settings", buildSettings())
        selectTab("Home")
    }

    private fun addTab(name: String, view: View) {
        tabViews[name] = view
        content.addView(view, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        val button = Button(this).apply {
            text = name
            isAllCaps = false
            textSize = 12f
            minWidth = 0
            minimumWidth = 0
            setPadding(dp(13), dp(7), dp(13), dp(7))
            setTextColor(MUTED)
            background = rounded(Color.TRANSPARENT, 18f, Color.TRANSPARENT)
            setOnClickListener { selectTab(name) }
        }
        tabButtons[name] = button
        tabRow.addView(button, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { marginEnd = dp(4) })
    }

    private fun selectTab(name: String) {
        for ((key, view) in tabViews) view.visibility = if (key == name) View.VISIBLE else View.GONE
        for ((key, button) in tabButtons) {
            val selected = key == name
            button.setTextColor(if (selected) BG else MUTED)
            button.background = if (selected) rounded(ACCENT, 18f, ACCENT) else rounded(Color.TRANSPARENT, 18f, Color.TRANSPARENT)
        }
    }

    private fun buildHome(): View {
        val column = column()
        val intro = card(
            "Koronos mobile runtime",
            body(
                text("This build turns the previous placeholder screen into a working, opt-in network console. Every action below is explicit: nothing scans, connects, or publishes your address until you tap a button.", 14f, TEXT),
                text("Features: public-address discovery, ISP-path diagnostics (DNS/TCP/TLS), internet search, opt-in peer-directory lookup, an owner-confirmed VoiceConnect WebRTC page, and a settings/proxy layer.", 13f, MUTED)
            )
        )
        column.addView(intro, cardParams())

        homeStatus = text("", 13f, TEXT).apply { setTextIsSelectable(true) }
        val quick = body(
            homeStatus,
            buttonRow(
                button("Discover address") { selectTab("Network"); discoverPublicAddress() },
                button("Run diagnostics") { selectTab("Diagnose"); runDiagnostics() }
            ),
            buttonRow(
                button("Refresh peers") { selectTab("Peers"); refreshPeers() },
                button("Open VoiceConnect") { selectTab("Voice") }
            ),
            text("This build never auto-connects VoiceConnect. The operator URL must be wss:// and the peer must match the approved node you configure.", 12f, MUTED)
        )
        column.addView(card("Status", quick), cardParams())

        homeLog = text("", 11f, TEXT).apply {
            typeface = Typeface.MONOSPACE
            setTextIsSelectable(true)
        }
        homeLogScroll = ScrollView(this).apply {
            addView(homeLog)
            setPadding(0, dp(4), 0, dp(4))
            layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(190))
        }
        val logBody = body(
            homeLogScroll,
            buttonRow(
                button("Clear log") { LogBus.clear(); refreshHomeLog() },
                button("Copy log") { copyToClipboard("log", LogBus.tail(200)); toast("Log copied") }
            )
        )
        column.addView(card("Verbose log (redacted)", logBody), cardParams())

        column.addView(
            card(
                "Limits",
                body(
                    text("• No production acceptance is claimed: there is no signed acceptance record or immutable production image.", 12f, MUTED),
                    text("• The mobile API has no OS-flash path. OEM authorization, bootloader locks, verified boot and FRP are never bypassed.", 12f, MUTED),
                    text("• WebRTC media and wss:// signalling need a real operator deployment and a device/WebView that supports WebRTC. The self-test exercises the real RTCPeerConnection stack locally.", 12f, MUTED)
                )
            ),
            cardParams()
        )
        return scroll(column)
    }

    private fun buildNetwork(): View {
        val column = column()
        networkResult = text("No address lookup has run yet.", 13f, TEXT).apply { setTextIsSelectable(true) }
        val body = body(
            networkResult,
            buttonRow(
                button("Discover public address") { discoverPublicAddress() },
                button("Copy result") { copyToClipboard("public-address", networkResult.text.toString()); toast("Copied") }
            ),
            text("The lookup contacts only the HTTPS endpoints configured in Settings, in order, and stops at the first valid answer. It also lists local interface addresses so you can compare.", 12f, MUTED)
        )
        column.addView(card("Public address", body), cardParams())

        val local = text("", 12f, MUTED).apply { setTextIsSelectable(true) }
        column.addView(
            card(
                "Device network",
                body(
                    local,
                    button("Refresh local view") {
                        local.text = localNetworkSummary()
                        networkResult.append("\n\n${localNetworkSummary()}")
                    }
                )
            ),
            cardParams()
        )
        local.text = localNetworkSummary()
        return scroll(column)
    }

    private fun buildDiagnostics(): View {
        val column = column()
        diagProbes = edit(snapshot.probes, "dns:example.com\ntcp:1.1.1.1:443\nhttps:https://www.wikipedia.org/", multiline = true)
        diagProbes.minLines = 6
        diagProbes.gravity = Gravity.TOP or Gravity.START
        diagResult = text("No probes have run.", 11f, TEXT).apply {
            typeface = Typeface.MONOSPACE
            setTextIsSelectable(true)
        }
        val body = body(
            text("Probe syntax: dns:<name> · tcp:<host>:<port> · https:<url>", 12f, ACCENT),
            diagProbes,
            buttonRow(
                button("Run probes") { runDiagnostics() },
                button("Save probes") { saveProbes() }
            ),
            text("DNS is checked with the platform resolver and directly against 1.1.1.1 and 8.8.8.8. HTTPS probes honor the configured proxy; DNS/TCP probes are always direct. A failure is evidence, not proof of ISP blocking: outages, captive portals and resolver policy look similar. Compare a second network or the proxy path before drawing conclusions.", 12f, MUTED),
            diagResult
        )
        column.addView(card("Reachability probes", body), cardParams())
        return scroll(column)
    }

    private fun buildSearch(): View {
        val column = column()
        searchQuery = edit("", "Search the public web", multiline = false)
        searchProvider = spinner(SearchService.PROVIDERS, snapshot.searchProvider)
        searchStatus = text("No search has run.", 12f, MUTED)
        searchResults = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val body = body(
            searchQuery,
            labelled("Provider", searchProvider),
            buttonRow(
                button("Search") { runSearch() },
                button("Clear") {
                    searchQuery.setText("")
                    searchResults.removeAllViews()
                    searchStatus.text = "No search has run."
                }
            ),
            searchStatus,
            searchResults,
            text("Queries are sent only when you tap Search. Results open in your browser over HTTPS; the app does not rewrite or proxy those page loads.", 12f, MUTED)
        )
        column.addView(card("Internet search", body), cardParams())
        return scroll(column)
    }

    private fun buildPeers(): View {
        val column = column()
        peersStatus = text("", 12f, TEXT).apply { setTextIsSelectable(true) }
        peersList = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val body = body(
            peersStatus,
            buttonRow(
                button("Refresh peers") { refreshPeers() },
                button("Edit discovery settings") { selectTab("Settings") }
            ),
            peersList,
            text("Peer records are directory entries only. This screen never dials, joins, or auto-connects to a peer. The discovery endpoint must be HTTPS and is disabled unless you explicitly enable it in Settings.", 12f, MUTED)
        )
        column.addView(card("Cross-internet discovery", body), cardParams())
        return scroll(column)
    }

    private fun buildVoice(): View {
        val column = column()
        voiceStatus = text("", 12f, TEXT).apply { setTextIsSelectable(true) }
        val body = body(
            voiceStatus,
            buttonRow(
                button("Run WebRTC self-test") { launchVoice(selfTest = true) },
                button("Start VoiceConnect…") { startVoiceConnect() }
            ),
            button("Edit VoiceConnect settings") { selectTab("Settings") },
            text("VoiceConnect requires all of: an operator wss:// URL, an approved peer node, at least one STUN/TURN server, and an explicit confirmation dialog. The WebRTC page refuses ws://, refuses a peer that does not match the approved node, and never starts on page load. Microphone access is requested only after you confirm.", 12f, MUTED),
            text("The self-test creates two real RTCPeerConnections in the page and opens a DataChannel. It does not contact an operator and does not use the microphone.", 12f, MUTED)
        )
        column.addView(card("VoiceConnect (operator signalling)", body), cardParams())
        return scroll(column)
    }

    private fun buildSettings(): View {
        val column = column()
        etEndpoints = edit(snapshot.publicIpEndpoints, "https://api.ipify.org?format=json", multiline = true)
        etEndpoints.minLines = 3
        cbProxy = check("Use an HTTP proxy for app requests", snapshot.proxyEnabled)
        spProxyType = spinner(listOf("HTTP", "SOCKS"), snapshot.proxyType)
        etProxyHost = edit(snapshot.proxyHost, "proxy.example.com")
        etProxyPort = edit(snapshot.proxyPort, "8080")
        etProxyUser = edit(snapshot.proxyUser, "optional username")
        etProxyPass = edit(snapshot.proxyPass, "optional password", password = true)
        etSettingsProbes = edit(snapshot.probes, "dns:example.com", multiline = true)
        etSettingsProbes.minLines = 5
        cbDiscovery = check("Enable opt-in peer directory lookup", snapshot.discoveryEnabled)
        etDiscoveryUrl = edit(snapshot.discoveryUrl, "https://discovery.example.com/peers")
        etDiscoveryToken = edit(snapshot.discoveryToken, "optional bearer token", password = true)
        etOperatorUrl = edit(snapshot.operatorUrl, "wss://operator.example.com/signal")
        etApprovedNode = edit(snapshot.approvedNode, "approved peer node id")
        etRoom = edit(snapshot.room, "lobby")
        etDisplayName = edit(snapshot.displayName, "Koronos Mobile")
        etIce = edit(snapshot.iceText, "stun:host:19302\nturns:host:5349?transport=tcp|user|credential", multiline = true)
        etIce.minLines = 3
        cbVerbose = check("Show redacted verbose log", snapshot.verboseLog)
        cbAutoDiscover = check("Discover my public address automatically on launch", snapshot.autoDiscoverOnLaunch)

        val body = body(
            text("Public address endpoints (one HTTPS URL per line)", 12f, ACCENT),
            etEndpoints,
            divider(),
            text("Proxy (app HTTP requests only; not a system VPN)", 12f, ACCENT),
            cbProxy,
            labelled("Type", spProxyType),
            labelled("Host", etProxyHost),
            labelled("Port", etProxyPort),
            labelled("Username", etProxyUser),
            labelled("Password", etProxyPass),
            text("Credentials are stored in app preferences, not encrypted. SOCKS authentication is not supported in this build; use an authenticated HTTP proxy.", 11f, MUTED),
            divider(),
            text("Default probes (one per line)", 12f, ACCENT),
            etSettingsProbes,
            divider(),
            text("Peer discovery (directory only)", 12f, ACCENT),
            cbDiscovery,
            labelled("Discovery URL (HTTPS)", etDiscoveryUrl),
            labelled("Bearer token", etDiscoveryToken),
            divider(),
            text("VoiceConnect", 12f, ACCENT),
            labelled("Operator signalling URL (wss:// only)", etOperatorUrl),
            labelled("Approved peer node", etApprovedNode),
            labelled("Room", etRoom),
            labelled("Display name", etDisplayName),
            labelled("ICE servers (url|user|credential per line)", etIce),
            text("TURN entries require credentials. The operator URL must not embed credentials. A connection is only attempted after the explicit confirmation dialog.", 11f, MUTED),
            divider(),
            cbVerbose,
            cbAutoDiscover,
            buttonRow(
                button("Save settings") { saveSnapshot(showToast = true) },
                button("Reset defaults") { confirmReset() }
            ),
            button("Copy redacted settings") { copyRedactedSettings() },
            text("Version ${BuildConfigInfo.VERSION_NAME} (${BuildConfigInfo.VERSION_CODE}) · ${BuildConfigInfo.APPLICATION_ID}", 11f, MUTED)
        )
        column.addView(card("Settings", body), cardParams())
        return scroll(column)
    }

    // ---------------------------------------------------------------- actions

    private fun discoverPublicAddress() {
        val config = snapshot.networkConfig()
        val endpoints = snapshot.endpointList()
        if (endpoints.isEmpty()) {
            toast("Add at least one HTTPS endpoint in Settings")
            return
        }
        runAsync("Discovering public address…", {
            PublicAddress.discover(config, endpoints, 6000) { attempt ->
                ui.post { LogBus.add("IP", PublicAddress.describe(attempt)) }
            }
        }) { report ->
            val text = StringBuilder()
            val chosen = report.chosen
            if (chosen?.ip != null) {
                text.append("Public address: ${chosen.ip}\n")
                text.append("Family: ${chosen.family ?: "?"} · source: ${PublicAddress.hostOf(chosen.source)} · ${chosen.elapsedMs} ms\n")
                if (!chosen.org.isNullOrBlank()) text.append("Organisation: ${chosen.org}\n")
                if (!chosen.country.isNullOrBlank()) text.append("Country: ${chosen.country}\n")
                if (!chosen.city.isNullOrBlank()) text.append("Region: ${chosen.city}\n")
                LogBus.add("IP", "Public ${chosen.family ?: "IP"} acquired via ${PublicAddress.hostOf(chosen.source)}")
            } else {
                text.append("No endpoint returned a public address.\n")
                LogBus.add("IP", "Public address discovery failed")
            }
            text.append("\nAttempts:\n")
            for (attempt in report.attempts) text.append("• ${PublicAddress.describe(attempt)}\n")
            text.append("\nLocal interfaces:\n")
            for (local in report.local) {
                text.append("• ${local.interfaceName} ${local.family} ${local.address}${if (local.loopback) " (loopback)" else ""}${if (!local.up) " (down)" else ""}\n")
            }
            text.append("\nTotal ${report.elapsedMs} ms")
            networkResult.text = text.toString()
            setStatus(if (chosen?.ip != null) "Public address resolved." else "No public address could be resolved.")
        }
    }

    private fun runDiagnostics() {
        val specs = parseProbeSpecs(diagProbes.text.toString())
        if (specs.isEmpty()) {
            toast("No valid probes")
            return
        }
        snapshot = snapshot.copy(probes = diagProbes.text.toString())
        store.save(snapshot)
        val config = snapshot.networkConfig()
        diagResult.text = "Running ${specs.size} probe group(s)…"
        runAsync("Running reachability probes…", {
            Diagnostics.run(specs, config, 6000) { outcome ->
                ui.post { LogBus.add("PROBE", "${if (outcome.ok) "ok" else "fail"} ${outcome.spec.kind} ${outcome.spec.target} ${outcome.latencyMs}ms ${outcome.detail}") }
            }
        }) { outcomes ->
            diagResult.text = Diagnostics.summarize(outcomes)
            val assessment = assessConnectivity(outcomes)
            setStatus(assessment.summary)
        }
    }

    private fun runSearch() {
        val query = searchQuery.text.toString()
        if (query.isBlank()) {
            toast("Enter a search query")
            return
        }
        val provider = searchProvider.selectedItem?.toString() ?: SearchService.PROVIDER_DUCKDUCKGO
        snapshot = snapshot.copy(searchProvider = provider)
        store.save(snapshot)
        searchStatus.text = "Searching…"
        searchResults.removeAllViews()
        runAsync("Searching with $provider…", {
            SearchService.search(query, provider, snapshot.networkConfig())
        }) { report ->
            searchStatus.text = SearchService.describe(report) + if (report.error != null) " · ${report.error}" else ""
            if (report.hits.isEmpty()) {
                searchResults.addView(text("No results.", 13f, MUTED))
            } else {
                for (hit in report.hits) searchResults.addView(searchHitView(hit))
            }
            setStatus("Search finished.")
        }
    }

    private fun refreshPeers() {
        if (!snapshot.discoveryEnabled) {
            peersStatus.text = "Peer discovery is disabled. Enable it explicitly in Settings."
            peersList.removeAllViews()
            return
        }
        if (validateHttpsUrl(snapshot.discoveryUrl) != null) {
            peersStatus.text = "Discovery URL is not a valid HTTPS endpoint. Fix it in Settings."
            peersList.removeAllViews()
            return
        }
        peersStatus.text = "Fetching peer directory…"
        peersList.removeAllViews()
        runAsync("Fetching peer directory…", {
            Discovery.fetch(snapshot.discoveryUrl, snapshot.discoveryToken, snapshot.networkConfig())
        }) { report ->
            peersStatus.text = Discovery.describe(report)
            if (report.error != null) {
                peersList.addView(text(report.error, 12f, WARN))
            } else if (report.peers.isEmpty()) {
                peersList.addView(text("The directory returned no peers.", 12f, MUTED))
            } else {
                for (peer in report.peers) peersList.addView(peerView(peer))
            }
            setStatus("Peer lookup finished.")
        }
    }

    private fun startVoiceConnect() {
        val validation = VoicePolicy.validate(
            etOperatorUrl.text.toString(),
            etApprovedNode.text.toString(),
            etRoom.text.toString(),
            etDisplayName.text.toString(),
            etIce.text.toString()
        )
        when (validation) {
            is VoiceValidation.Invalid -> showErrors("VoiceConnect settings", validation.errors)
            is VoiceValidation.Ok -> {
                val config = validation.config
                AlertDialog.Builder(this)
                    .setTitle("Connect to this operator?")
                    .setMessage(
                        "Operator: ${config.operatorUrl}\n" +
                            "Approved node: ${config.approvedNode}\n" +
                            "Room: ${config.room}\n" +
                            "Display name: ${config.displayName}\n" +
                            "ICE servers: ${config.ice.size}\n\n" +
                            "This starts a real RTCPeerConnection and may use the microphone after Android grants permission. It does not start automatically and you can disconnect at any time."
                    )
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Connect") { _, _ ->
                        launchVoiceActivity(config, selfTest = false, confirmed = true)
                    }
                    .show()
            }
        }
    }

    private fun launchVoice(selfTest: Boolean) {
        val ice = parseIceServers(etIce.text.toString())
        if (ice.errors.isNotEmpty() || ice.servers.isEmpty()) {
            showErrors("ICE configuration", ice.errors.ifEmpty { listOf("At least one STUN/TURN server is required") })
            return
        }
        if (!selfTest) {
            startVoiceConnect()
            return
        }
        val validation = VoicePolicy.validate(
            "wss://selftest.invalid/signal",
            "selftest-node",
            "selftest",
            "Koronos self-test",
            etIce.text.toString()
        )
        when (validation) {
            is VoiceValidation.Invalid -> showErrors("VoiceConnect settings", validation.errors)
            is VoiceValidation.Ok -> launchVoiceActivity(validation.config.copy(operatorUrl = "wss://selftest.invalid/signal", approvedNode = "selftest-node", room = "selftest"), selfTest = true, confirmed = false)
        }
    }

    private fun launchVoiceActivity(config: VoiceConfig, selfTest: Boolean, confirmed: Boolean) {
        val intent = Intent(this, VoiceConnectActivity::class.java).apply {
            putExtra(VoiceConnectActivity.EXTRA_CONFIG_JSON, VoicePolicy.toJsConfigJson(config))
            putExtra(VoiceConnectActivity.EXTRA_SELF_TEST, selfTest)
            putExtra(VoiceConnectActivity.EXTRA_CONFIRMED, confirmed)
        }
        startActivity(intent)
    }

    private fun saveProbes() {
        etSettingsProbes.setText(diagProbes.text.toString())
        saveSnapshot(showToast = true)
    }

    private fun saveSnapshot(showToast: Boolean) {
        val updated = snapshot.copy(
            publicIpEndpoints = etEndpoints.text.toString(),
            proxyEnabled = cbProxy.isChecked,
            proxyType = spProxyType.selectedItem?.toString() ?: "HTTP",
            proxyHost = etProxyHost.text.toString(),
            proxyPort = etProxyPort.text.toString(),
            proxyUser = etProxyUser.text.toString(),
            proxyPass = etProxyPass.text.toString(),
            probes = etSettingsProbes.text.toString(),
            discoveryEnabled = cbDiscovery.isChecked,
            discoveryUrl = etDiscoveryUrl.text.toString(),
            discoveryToken = etDiscoveryToken.text.toString(),
            operatorUrl = etOperatorUrl.text.toString(),
            approvedNode = etApprovedNode.text.toString(),
            room = etRoom.text.toString(),
            displayName = etDisplayName.text.toString(),
            iceText = etIce.text.toString(),
            verboseLog = cbVerbose.isChecked,
            autoDiscoverOnLaunch = cbAutoDiscover.isChecked
        )
        val problems = updated.problems()
        if (problems.isNotEmpty()) {
            showErrors("Settings need attention", problems)
            return
        }
        snapshot = updated
        store.save(snapshot)
        diagProbes.setText(snapshot.probes)
        refreshSummaries()
        updateTabsEnabled()
        if (showToast) toast("Settings saved")
        setStatus("Settings saved.")
        LogBus.add("SETTINGS", "saved; proxy=${snapshot.proxyEnabled}; discovery=${snapshot.discoveryEnabled}; endpoints=${snapshot.endpointList().size}")
    }

    private fun confirmReset() {
        AlertDialog.Builder(this)
            .setTitle("Reset settings?")
            .setMessage("This clears endpoints, proxy credentials, discovery token, and VoiceConnect settings.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Reset") { _, _ ->
                store.reset()
                snapshot = store.load()
                populateSettingsFields()
                refreshSummaries()
                updateTabsEnabled()
                toast("Defaults restored")
            }
            .show()
    }

    private fun populateSettingsFields() {
        etEndpoints.setText(snapshot.publicIpEndpoints)
        cbProxy.isChecked = snapshot.proxyEnabled
        spProxyType.setSelection(if (snapshot.proxyType.equals("SOCKS", true)) 1 else 0)
        etProxyHost.setText(snapshot.proxyHost)
        etProxyPort.setText(snapshot.proxyPort)
        etProxyUser.setText(snapshot.proxyUser)
        etProxyPass.setText(snapshot.proxyPass)
        etSettingsProbes.setText(snapshot.probes)
        diagProbes.setText(snapshot.probes)
        cbDiscovery.isChecked = snapshot.discoveryEnabled
        etDiscoveryUrl.setText(snapshot.discoveryUrl)
        etDiscoveryToken.setText(snapshot.discoveryToken)
        etOperatorUrl.setText(snapshot.operatorUrl)
        etApprovedNode.setText(snapshot.approvedNode)
        etRoom.setText(snapshot.room)
        etDisplayName.setText(snapshot.displayName)
        etIce.setText(snapshot.iceText)
        cbVerbose.isChecked = snapshot.verboseLog
        cbAutoDiscover.isChecked = snapshot.autoDiscoverOnLaunch
    }

    // ---------------------------------------------------------------- rendering

    private fun refreshSummaries() {
        homeStatus.text = buildString {
            append("Device: ${Build.MANUFACTURER} ${Build.MODEL} · Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\n")
            append("Network: ${activeTransport()}\n")
            append("Proxy: ${if (snapshot.proxyEnabled) "${snapshot.proxyType} ${snapshot.proxyHost}:${snapshot.proxyPort}" else "off"}\n")
            append("Peer discovery: ${if (snapshot.discoveryEnabled) "enabled (opt-in)" else "disabled"}\n")
            val voice = VoicePolicy.requireConfigured(snapshot.operatorUrl, snapshot.approvedNode, snapshot.iceText)
            append("VoiceConnect: ${if (voice.isEmpty()) "configured; explicit confirm required" else "not configured (${voice.size} issue(s))"}")
        }
        val enabled = snapshot.discoveryEnabled
        peersStatus.text = buildString {
            append(if (enabled) "Opt-in directory lookup is enabled." else "Opt-in directory lookup is disabled.")
            if (snapshot.discoveryUrl.isNotBlank()) append("\nEndpoint: ${snapshot.discoveryUrl}")
            append("\nToken: ${if (snapshot.discoveryToken.isBlank()) "not set" else "set (redacted)"}")
            append("\nNo peer is contacted automatically.")
        }
        voiceStatus.text = buildString {
            val errors = VoicePolicy.requireConfigured(snapshot.operatorUrl, snapshot.approvedNode, snapshot.iceText)
            if (errors.isEmpty()) {
                append("Ready; nothing is connected.\n")
                val validation = VoicePolicy.validate(snapshot.operatorUrl, snapshot.approvedNode, snapshot.room, snapshot.displayName, snapshot.iceText)
                if (validation is VoiceValidation.Ok) append(VoicePolicy.maskedSummary(validation.config))
            } else {
                append("Not configured:\n")
                for (error in errors) append("• $error\n")
            }
        }
    }

    private fun updateTabsEnabled() {
        val peers = tabButtons["Peers"]
        peers?.alpha = if (snapshot.discoveryEnabled) 1f else 0.55f
    }

    private fun refreshHomeLog() {
        homeLog.text = LogBus.tail(180)
        homeLogScroll.post { homeLogScroll.fullScroll(View.FOCUS_DOWN) }
    }

    private fun searchHitView(hit: SearchHit): View {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(9), dp(10), dp(9))
            background = rounded(INPUT, 10f, BORDER)
            isClickable = true
            isFocusable = true
            setOnClickListener { openUrl(hit.url) }
        }
        box.addView(text(hit.title, 14f, ACCENT, true))
        box.addView(text(SearchService.hostOf(hit.url), 11f, MUTED))
        if (hit.snippet.isNotBlank()) box.addView(text(SearchService.snippetOneLine(hit.snippet), 12f, TEXT))
        val params = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        params.bottomMargin = dp(8)
        box.layoutParams = params
        return box
    }

    private fun peerView(peer: PeerInfo): View {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(9), dp(10), dp(9))
            background = rounded(INPUT, 10f, BORDER)
        }
        box.addView(text(peer.id, 14f, ACCENT, true))
        box.addView(text("endpoint: ${peer.endpoint ?: "not published"}", 12f, TEXT))
        if (peer.capabilities.isNotEmpty()) box.addView(text("capabilities: ${peer.capabilities.joinToString(", ")}", 11f, MUTED))
        if (!peer.lastSeen.isNullOrBlank()) box.addView(text("last seen: ${peer.lastSeen}", 11f, MUTED))
        val params = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        params.bottomMargin = dp(8)
        box.layoutParams = params
        return box
    }

    private fun activeTransport(): String {
        return try {
            val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
            val network = cm.activeNetwork ?: return "offline"
            val caps = cm.getNetworkCapabilities(network) ?: return "unknown"
            val transports = ArrayList<String>()
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) transports.add("Wi-Fi")
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) transports.add("cellular")
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) transports.add("Ethernet")
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)) transports.add("VPN")
            if (caps.hasTransport(NetworkCapabilities.TRANSPORT_BLUETOOTH)) transports.add("Bluetooth")
            val validated = if (caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)) "validated" else "not validated"
            val metered = if (!caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)) "metered" else "unmetered"
            "${transports.ifEmpty { listOf("unknown") }.joinToString("+")}, $validated, $metered"
        } catch (e: Exception) {
            "unavailable (${e.javaClass.simpleName})"
        }
    }

    private fun localNetworkSummary(): String {
        val out = StringBuilder()
        out.append("Device: ${Build.MANUFACTURER} ${Build.MODEL}\n")
        out.append("Android: ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\n")
        out.append("Transport: ${activeTransport()}\n")
        out.append("Local addresses:\n")
        val locals = PublicAddress.localAddresses()
        if (locals.isEmpty()) out.append("• none visible\n")
        for (local in locals) {
            out.append("• ${local.interfaceName} ${local.family} ${local.address}${if (local.loopback) " (loopback)" else ""}${if (!local.up) " (down)" else ""}\n")
        }
        return out.toString().trimEnd()
    }

    // ---------------------------------------------------------------- async + helpers

    private fun <T> runAsync(started: String, work: () -> T, done: (T) -> Unit) {
        if (busy) {
            toast("Another task is already running")
            return
        }
        busy = true
        progress.visibility = View.VISIBLE
        setStatus(started)
        LogBus.add("TASK", started)
        io.execute {
            try {
                val result = work()
                ui.post {
                    busy = false
                    progress.visibility = View.GONE
                    done(result)
                }
            } catch (t: Throwable) {
                ui.post {
                    busy = false
                    progress.visibility = View.GONE
                    setStatus("Failed: ${t.message ?: t.javaClass.simpleName}")
                    LogBus.add("ERROR", "${t.javaClass.simpleName}: ${t.message}")
                    toast("Task failed: ${t.message ?: t.javaClass.simpleName}")
                }
            }
        }
    }

    private fun setStatus(message: String) {
        val trimmed = message.trim()
        statusText.text = trimmed
        if (snapshot.verboseLog) LogBus.add("STATUS", trimmed)
    }

    private fun showErrors(title: String, errors: List<String>) {
        AlertDialog.Builder(this)
            .setTitle(title)
            .setMessage(errors.joinToString("\n") { "• $it" })
            .setPositiveButton("OK", null)
            .show()
    }

    private fun openUrl(url: String) {
        if (!url.startsWith("https://", true)) {
            toast("Only HTTPS links are opened")
            return
        }
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (e: Exception) {
            toast("No browser available")
        }
    }

    private fun copyToClipboard(label: String, value: String) {
        val manager = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        manager.setPrimaryClip(ClipData.newPlainText(label, redact(value)))
    }

    private fun copyRedactedSettings() {
        val text = buildString {
            append("public_ip_endpoints=${snapshot.publicIpEndpoints}\n")
            append("proxy_enabled=${snapshot.proxyEnabled}\n")
            append("proxy_type=${snapshot.proxyType}\n")
            append("proxy_host=${snapshot.proxyHost}\n")
            append("proxy_port=${snapshot.proxyPort}\n")
            append("proxy_user=${snapshot.proxyUser}\n")
            append("proxy_pass=${if (snapshot.proxyPass.isEmpty()) "" else "***"}\n")
            append("probes=${snapshot.probes}\n")
            append("search_provider=${snapshot.searchProvider}\n")
            append("discovery_enabled=${snapshot.discoveryEnabled}\n")
            append("discovery_url=${snapshot.discoveryUrl}\n")
            append("discovery_token=${if (snapshot.discoveryToken.isEmpty()) "" else "***"}\n")
            append("operator_url=${snapshot.operatorUrl}\n")
            append("approved_node=${snapshot.approvedNode}\n")
            append("room=${snapshot.room}\n")
            append("display_name=${snapshot.displayName}\n")
            append("ice=${snapshot.iceText}\n")
            append("verbose_log=${snapshot.verboseLog}\n")
            append("auto_discover=${snapshot.autoDiscoverOnLaunch}\n")
        }
        copyToClipboard("redacted-settings", text)
        toast("Redacted settings copied")
    }

    private fun toast(message: String) = Toast.makeText(this, message, Toast.LENGTH_SHORT).show()

    // ---------------------------------------------------------------- view helpers

    private fun column(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(14), dp(14), dp(14), dp(28))
    }

    private fun scroll(child: View): ScrollView = ScrollView(this).apply {
        isFillViewport = true
        addView(child)
    }

    private fun body(vararg views: View): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        for (view in views) {
            val params = (view.layoutParams as? LinearLayout.LayoutParams)
                ?: LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            params.width = ViewGroup.LayoutParams.MATCH_PARENT
            if (params.height == 0) params.height = ViewGroup.LayoutParams.WRAP_CONTENT
            params.topMargin = dp(6)
            addView(view, params)
        }
    }

    private fun card(title: String, content: LinearLayout): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(14), dp(13), dp(14), dp(14))
        background = rounded(PANEL, 14f, BORDER)
        if (title.isNotBlank()) addView(text(title, 14f, ACCENT, true))
        addView(content)
    }

    private fun cardParams(): LinearLayout.LayoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { bottomMargin = dp(12) }

    private fun buttonRow(vararg buttons: Button): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        for (button in buttons) {
            addView(button, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(6) })
        }
    }

    private fun button(label: String, action: () -> Unit): Button = Button(this).apply {
        text = label
        isAllCaps = false
        textSize = 12f
        minHeight = dp(42)
        setTextColor(BG)
        background = rounded(ACCENT, 10f, ACCENT)
        setOnClickListener { action() }
    }

    private fun text(value: String, sizeSp: Float, color: Int, bold: Boolean = false): TextView = TextView(this).apply {
        text = value
        textSize = sizeSp
        setTextColor(color)
        if (bold) typeface = Typeface.DEFAULT_BOLD
        setLineSpacing(dp(2).toFloat(), 1f)
        setTextIsSelectable(false)
    }

    private fun edit(value: String, hint: String, multiline: Boolean = false, password: Boolean = false): EditText = EditText(this).apply {
        setText(value)
        this.hint = hint
        textSize = 13f
        setTextColor(TEXT)
        setHintTextColor(MUTED)
        background = rounded(INPUT, 8f, BORDER)
        setPadding(dp(10), dp(8), dp(10), dp(8))
        inputType = when {
            password -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            multiline -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            else -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
        }
        if (!multiline) maxLines = 1
    }

    private fun check(label: String, checked: Boolean): CheckBox = CheckBox(this).apply {
        text = label
        isChecked = checked
        textSize = 12f
        setTextColor(TEXT)
        buttonTintList = android.content.res.ColorStateList.valueOf(ACCENT)
    }

    private fun spinner(items: List<String>, selected: String): Spinner = Spinner(this).apply {
        adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_item, items).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }
        val idx = items.indexOfFirst { it.equals(selected, true) }
        if (idx >= 0) setSelection(idx)
        backgroundTintList = android.content.res.ColorStateList.valueOf(ACCENT)
    }

    private fun labelled(label: String, view: View): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        addView(text(label, 11f, MUTED))
        addView(view)
    }

    private fun divider(): View = View(this).apply {
        setBackgroundColor(BORDER)
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)).apply { topMargin = dp(10); bottomMargin = dp(6) }
    }

    private fun rounded(fill: Int, radiusDp: Float, stroke: Int): GradientDrawable = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = radiusDp * resources.displayMetrics.density
        if (stroke != Color.TRANSPARENT) setStroke(dp(1), stroke)
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private companion object {
        const val BG = 0xFF0B1220.toInt()
        const val PANEL = 0xFF111A2E.toInt()
        const val INPUT = 0xFF0E1626.toInt()
        const val BORDER = 0xFF22304A.toInt()
        const val TEXT = 0xFFE6EDF7.toInt()
        const val MUTED = 0xFF9AA9C0.toInt()
        const val ACCENT = 0xFF55D6FF.toInt()
        const val WARN = 0xFFFFB86B.toInt()
    }
}

/** Small build constants kept here so the manual build and Gradle build agree. */
object BuildConfigInfo {
    const val VERSION_NAME = "0.4.0"
    const val VERSION_CODE = 4
    const val APPLICATION_ID = "com.amerhwitat.chimera.mobile"
}

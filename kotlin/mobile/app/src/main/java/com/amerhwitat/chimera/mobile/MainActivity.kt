package com.amerhwitat.chimera.mobile

import android.app.Activity
import android.content.Intent
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.net.wifi.WifiManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/**
 * Functional mobile control surface. Network diagnostics are opt-in and disclose
 * the public IP only to ipinfo.io over HTTPS when the user taps the diagnostic.
 * VPN/proxy controls open Android's own settings; this app never silently routes
 * traffic or installs a VPN profile.
 */
class MainActivity : Activity() {
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private lateinit var output: TextView
    private lateinit var searchQuery: EditText
    private lateinit var status: TextView
    private var nsd: NsdManager? = null
    private var discovery: NsdManager.DiscoveryListener? = null
    private var multicastLock: WifiManager.MulticastLock? = null
    private val peers = linkedSetOf<String>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        nsd = getSystemService(NSD_SERVICE) as NsdManager
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 24, 24, 24)
        }
        val scroller = ScrollView(this)
        val page = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val heading = TextView(this).apply {
            text = "Chimera II OS — Mobile"
            textSize = 25f
            setPadding(0, 0, 0, 12)
        }
        status = TextView(this).apply {
            text = "Ready • Network tools run only when requested"
            textSize = 14f
            setPadding(0, 0, 0, 16)
        }
        output = TextView(this).apply {
            text = "Choose a control below. Internet diagnostics query the public IP/ISP provider only after you press the button."
            textSize = 14f
            setTextIsSelectable(true)
            setPadding(12, 12, 12, 12)
        }
        page.addView(heading)
        page.addView(status)
        addButton(page, "Check internet + public IP / ISP", ::checkInternet)
        searchQuery = EditText(this).apply {
            hint = "Search the internet"
            setSingleLine(true)
            imeOptions = EditorInfo.IME_ACTION_SEARCH
            setTextSize(16f)
        }
        page.addView(searchQuery)
        searchQuery.setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_SEARCH) { webSearch(); true } else false
        }
        addButton(page, "Search the web", ::webSearch)
        addButton(page, "Open browser", ::openBrowser)
        addButton(page, "Discover nearby Chimera nodes (LAN)", ::startDiscovery)
        addButton(page, "Stop node discovery", ::stopDiscovery)
        addButton(page, "Android network settings", { openSettings(Settings.ACTION_WIRELESS_SETTINGS) })
        addButton(page, "Wi-Fi / proxy settings", { openSettings(Settings.ACTION_WIFI_SETTINGS) })
        addButton(page, "VPN settings", { openSettings(Settings.ACTION_VPN_SETTINGS) })
        addButton(page, "System settings", { openSettings(Settings.ACTION_SETTINGS) })
        page.addView(output)
        scroller.addView(page)
        root.addView(scroller)
        setContentView(root)
    }

    private fun addButton(parent: LinearLayout, label: String, action: () -> Unit) {
        val button = Button(this).apply {
            text = label
            isAllCaps = false
            setOnClickListener {
                status.text = "$label …"
                try { action() } catch (e: Exception) { show(label + " failed: " + e.javaClass.simpleName + ": " + e.message) }
            }
        }
        parent.addView(button, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply { bottomMargin = 6 })
    }

    private fun show(message: String) {
        main.post {
            output.text = message
            status.text = "Updated • " + java.text.DateFormat.getTimeInstance().format(java.util.Date())
        }
    }

    private fun openSettings(action: String) {
        try {
            startActivity(Intent(action))
        } catch (_: Exception) {
            startActivity(Intent(Settings.ACTION_SETTINGS))
        }
    }

    private fun webSearch() {
        val query = searchQuery.text.toString().trim()
        if (query.isBlank()) {
            show("Enter a search phrase first.")
            searchQuery.requestFocus()
            return
        }
        val url = "https://www.google.com/search?q=" + android.net.Uri.encode(query)
        try { startActivity(Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url))) }
        catch (e: Exception) { show("No browser is available to open the search: ${e.message}") }
    }

    private fun openBrowser() {
        try { startActivity(Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://www.google.com/"))) }
        catch (e: Exception) { show("No browser is available: " + e.message) }
    }

    private fun checkInternet() {
        status.text = "Checking connectivity, public IP and ISP…"
        output.text = "Testing Android network state and HTTPS reachability…"
        worker.execute {
          try {
            val cm = getSystemService(CONNECTIVITY_SERVICE) as ConnectivityManager
            val network = cm.activeNetwork
            val caps = if (network != null) cm.getNetworkCapabilities(network) else null
            val transport = when {
                caps?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true -> "Wi-Fi"
                caps?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true -> "Cellular"
                caps?.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) == true -> "Ethernet"
                caps?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true -> "VPN"
                else -> "Unknown / offline"
            }
            val validated = caps?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) == true
            val captive = caps?.hasCapability(NetworkCapabilities.NET_CAPABILITY_CAPTIVE_PORTAL) == true
            val dns = listOf("ipinfo.io", "connectivitycheck.gstatic.com", "www.cloudflare.com").joinToString("\n") { host ->
                try { "DNS $host: " + java.net.InetAddress.getAllByName(host).joinToString { it.hostAddress } }
                catch (e: Exception) { "DNS $host failed: ${e.javaClass.simpleName}" }
            }
            val reachability = try {
                val c = URL("https://connectivitycheck.gstatic.com/generate_204").openConnection() as HttpURLConnection
                c.connectTimeout = 7000
                c.readTimeout = 7000
                c.requestMethod = "GET"
                val code = c.responseCode
                c.disconnect()
                "HTTPS reachability: HTTP $code"
            } catch (e: Exception) { "HTTPS reachability failed: ${e.javaClass.simpleName}: ${e.message}" }
            val secondaryHttps = try {
                val c = URL("https://www.cloudflare.com/cdn-cgi/trace").openConnection() as HttpURLConnection
                c.connectTimeout = 7000
                c.readTimeout = 7000
                val code = c.responseCode
                c.disconnect()
                "Cloudflare HTTPS: HTTP $code"
            } catch (e: Exception) { "Cloudflare HTTPS failed: ${e.javaClass.simpleName}: ${e.message}" }
            val isp = try {
                val c = URL("https://ipinfo.io/json").openConnection() as HttpURLConnection
                c.connectTimeout = 8000
                c.readTimeout = 8000
                c.setRequestProperty("Accept", "application/json")
                val body = c.inputStream.bufferedReader().use { it.readText() }
                c.disconnect()
                val json = org.json.JSONObject(body)
                val ip = json.optString("ip", "unavailable")
                val org = json.optString("org", "ISP/ASN unavailable")
                val city = json.optString("city", "")
                val region = json.optString("region", "")
                val country = json.optString("country", "")
                "Public IP: $ip\nISP / ASN: $org\nApproximate region: ${listOf(city, region, country).filter { it.isNotBlank() }.joinToString(", ")}"
            } catch (e: Exception) { "Public IP / ISP lookup failed: ${e.javaClass.simpleName}: ${e.message}" }
            show("Transport: $transport\nAndroid validated internet: $validated\nCaptive portal reported: $captive\n$dns\n$reachability\n$secondaryHttps\n$isp\n\nISP blocking is not proven by a failed request. Compare DNS, HTTPS reachability and a second network; VPN/proxy settings are available above. The IP/ISP lookup shares your public IP with ipinfo.io.")
          } catch (e: Exception) {
            show("Diagnostics failed: " + e.javaClass.simpleName + ": " + e.message)
          }
        }
    }

    private fun startDiscovery() {
        stopDiscovery()
        peers.clear()
        val manager = nsd ?: return
        val listener = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(type: String) { show("Scanning local network for advertised _chimera-node._tcp services…") }
            override fun onServiceFound(info: NsdServiceInfo) {
                manager.resolveService(info, object : NsdManager.ResolveListener {
                    override fun onResolveFailed(service: NsdServiceInfo, errorCode: Int) {}
                    override fun onServiceResolved(service: NsdServiceInfo) {
                        val address = service.host?.hostAddress ?: "address unavailable"
                        synchronized(peers) { peers.add("${service.serviceName} — $address:${service.port}") }
                        show("Local advertised nodes:\n" + synchronized(peers) { peers.joinToString("\n").ifBlank { "None found yet" } } +
                            "\n\nDiscovery is LAN-only and opt-in. Internet peers require a configured rendezvous/signaling service.")
                    }
                })
            }
            override fun onServiceLost(info: NsdServiceInfo) {}
            override fun onDiscoveryStopped(type: String) {}
            override fun onStartDiscoveryFailed(type: String, errorCode: Int) { show("LAN discovery failed to start (code $errorCode).") ; stopDiscovery() }
            override fun onStopDiscoveryFailed(type: String, errorCode: Int) { show("LAN discovery stop failed (code $errorCode).") }
        }
        discovery = listener
        try {
            val wifi = getSystemService(WIFI_SERVICE) as WifiManager
            multicastLock = wifi.createMulticastLock("chimera-node-discovery").apply {
                setReferenceCounted(false)
                acquire()
            }
            manager.discoverServices("_chimera-node._tcp.", NsdManager.PROTOCOL_DNS_SD, listener)
        }
        catch (e: Exception) { show("LAN discovery unavailable: ${e.message}") }
    }

    private fun stopDiscovery() {
        val listener = discovery
        if (listener != null) {
            try { nsd?.stopServiceDiscovery(listener) } catch (_: Exception) {}
            discovery = null
        }
        multicastLock?.let { lock ->
            if (lock.isHeld) lock.release()
        }
        multicastLock = null
    }

    override fun onDestroy() {
        stopDiscovery()
        worker.shutdownNow()
        super.onDestroy()
    }
}

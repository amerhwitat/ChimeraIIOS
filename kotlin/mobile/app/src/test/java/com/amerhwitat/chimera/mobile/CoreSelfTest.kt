package com.amerhwitat.chimera.mobile

import java.util.concurrent.atomic.AtomicInteger

/**
 * JVM self-test for the pure-logic half of the app.
 *
 * This is NOT an Android instrumentation test. It runs on the desktop JVM and proves the
 * policy/parsing layer only. Network reachability, WebView WebRTC and microphone behaviour are
 * NOT covered here and must be proven on a real device.
 *
 * Run with: java -cp classes;json.jar;test-classes com.amerhwitat.chimera.mobile.CoreSelfTestKt
 */

private var passed = 0
private val failures = ArrayList<String>()

private fun expect(name: String, condition: Boolean, detail: String = "") {
    if (condition) {
        passed++
    } else {
        failures.add(if (detail.isEmpty()) name else "$name — $detail")
    }
}

private fun expectEq(name: String, actual: Any?, expected: Any?) {
    expect(name, actual == expected, "expected <$expected> but was <$actual>")
}

fun main() {
    hashing()
    urlPolicy()
    probeParsing()
    iceParsing()
    identifierPolicy()
    redaction()
    connectivityAssessment()
    publicAddressParsing()
    searchParsing()
    discoveryParsing()
    voicePolicy()
    httpRefusal()
    settingsValidation()
    logBus()

    println("PASSED=$passed FAILED=${failures.size}")
    for (f in failures) println("FAIL: $f")
    if (failures.isEmpty()) println("SELF-TEST RESULT: PASS")
    else {
        println("SELF-TEST RESULT: FAIL")
        kotlin.system.exitProcess(1)
    }
}

private fun hashing() {
    expectEq("sha256(abc)", sha256Hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    expectEq("sha256(empty)", sha256Hex(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
    expect("sha256 hex form", isSha256Hex(sha256Hex("x")))
    expect("sha256 rejects short", !isSha256Hex("abc"))
    expect("constantTime equal", constantTimeEquals(sha256Hex("a"), sha256Hex("a").uppercase()))
    expect("constantTime unequal", !constantTimeEquals(sha256Hex("a"), sha256Hex("b")))
    expect("constantTime different lengths", !constantTimeEquals("abc", "abcd"))
}

private fun urlPolicy() {
    expect("wss ok", validateWssUrl("wss://operator.example.com/signal") == null)
    expect("wss rejects ws", validateWssUrl("ws://operator.example.com/signal") != null)
    expect("wss rejects https", validateWssUrl("https://operator.example.com/signal") != null)
    expect("wss rejects embedded credentials", validateWssUrl("wss://user:pass@operator.example.com/s") != null)
    expect("wss rejects fragment", validateWssUrl("wss://operator.example.com/s#frag") != null)
    expect("wss rejects missing host", validateWssUrl("wss:///signal") != null)
    expect("wss rejects empty", validateWssUrl("   ") != null)
    expect("wss rejects control chars", validateWssUrl("wss://operator.example.com/\u0000") != null)
    expect("https ok", validateHttpsUrl("https://api.ipify.org/?format=json") == null)
    expect("https rejects http", validateHttpsUrl("http://api.ipify.org/") != null)
    expect("normalizeWss ok", normalizeWss("wss://operator.example.com/s") == "wss://operator.example.com/s")
    expect("normalizeWss bad", normalizeWss("ws://x.example.com/s") == null)
}

private fun probeParsing() {
    val text = """
        # comment
        dns:example.com
        dns:www.wikipedia.org
        tcp:1.1.1.1:443
        tcp:[2001:db8::1]:53
        https:https://www.wikipedia.org/
        https:example.org
        nonsense line
        tcp:host:99999
    """.trimIndent()
    val specs = parseProbeSpecs(text)
    expectEq("probe count", specs.size, 6)
    expect("dns parsed", specs.any { it.kind == ProbeKind.DNS && it.target == "example.com" })
    expect("tcp parsed", specs.any { it.kind == ProbeKind.TCP && it.port == 443 && it.target == "1.1.1.1" })
    expect("tcp ipv6 parsed", specs.any { it.kind == ProbeKind.TCP && it.target == "2001:db8::1" && it.port == 53 })
    expect("https parsed", specs.any { it.kind == ProbeKind.HTTPS && it.target == "https://www.wikipedia.org/" })
    expect("https bare host normalized", specs.any { it.kind == ProbeKind.HTTPS && it.target == "https://example.org" })
    expect("invalid port dropped", specs.none { it.kind == ProbeKind.TCP && it.port !in 1..65535 })
    expect("dedup", parseProbeSpecs("dns:a.example\ndns:a.example").size == 1)
    expect("empty", parseProbeSpecs("").isEmpty())
}

private fun iceParsing() {
    val ok = parseIceServers("stun:stun.l.google.com:19302")
    expect("stun accepted", ok.servers.size == 1 && ok.errors.isEmpty())
    val turnNoCreds = parseIceServers("turn:turn.example.com:3478")
    expect("turn without creds rejected", turnNoCreds.servers.isEmpty() && turnNoCreds.errors.isNotEmpty())
    val turn = parseIceServers("turns:turn.example.com:5349?transport=tcp|user|credential")
    expect("turn with creds accepted", turn.servers.size == 1 && turn.servers[0].username == "user")
    val bad = parseIceServers("ftp://example.com")
    expect("bad scheme rejected", bad.servers.isEmpty() && bad.errors.isNotEmpty())
    val capped = parseIceServers((1..12).joinToString("\n") { "stun:stun$it.example.com:19302" })
    expect("cap at 8", capped.servers.size == 8 && capped.errors.isNotEmpty())
}

private fun identifierPolicy() {
    expect("node ok", validateApprovedNode("peer-01.local:9000") == null)
    expect("node empty", validateApprovedNode("") != null)
    expect("node too short", validateApprovedNode("ab") != null)
    expect("node bad chars", validateApprovedNode("bad node!") != null)
    expect("node too long", validateApprovedNode("a".repeat(129)) != null)
    expect("room ok", validateRoom("lobby-1") == null)
    expect("room empty", validateRoom(" ") != null)
    expect("room slash", validateRoom("a/b") != null)
    expect("room too long", validateRoom("a".repeat(97)) != null)
}

private fun redaction() {
    val text = redact("Authorization: Bearer abc.def.ghi\npassword=hunter2&token=zzz\nwss://user:pass@host/x")
    expect("bearer redacted", !text.contains("abc.def.ghi"))
    expect("password redacted", !text.contains("hunter2"))
    expect("token redacted", !text.contains("zzz"))
    expect("url creds redacted", !text.contains("user:pass@"))
    expect("redact keeps shape", text.contains("Authorization"))
}

private fun connectivityAssessment() {
    expectEq("empty assessment", assessConnectivity(emptyList()).level, "none")
    val directOnlyOk = listOf(
        ProbeOutcome(ProbeSpec(ProbeKind.DNS, "example.com"), true, 1, "ok", ""),
        ProbeOutcome(ProbeSpec(ProbeKind.TCP, "1.1.1.1", 443), true, 1, "ok", ""),
        ProbeOutcome(ProbeSpec(ProbeKind.HTTPS, "https://example.com/"), true, 1, "ok", "")
    )
    expectEq("direct ok", assessConnectivity(directOnlyOk).level, "ok")

    val blocked = listOf(
        ProbeOutcome(ProbeSpec(ProbeKind.DNS, "example.com"), false, 1, "fail", "", ProbeFailure.DNS),
        ProbeOutcome(ProbeSpec(ProbeKind.TCP, "1.1.1.1", 443), false, 1, "fail", "", ProbeFailure.TIMEOUT),
        ProbeOutcome(ProbeSpec(ProbeKind.HTTPS, "https://example.com/"), false, 1, "fail", "", ProbeFailure.TIMEOUT)
    )
    expectEq("blocked", assessConnectivity(blocked).level, "blocked-or-outage")
    expect("blocked summary mentions second network", assessConnectivity(blocked).summary.contains("second network"))

    val proxyWorks = blocked + ProbeOutcome(ProbeSpec(ProbeKind.HTTPS, "https://example.com/"), true, 5, "ok", "", ProbeFailure.NONE, viaProxy = true)
    expectEq("proxy comparison", assessConnectivity(proxyWorks).level, "filtered-direct")
    expect("proxy comparison not proof", assessConnectivity(proxyWorks).summary.contains("not proof") || assessConnectivity(proxyWorks).summary.contains("still required"))
}

private fun publicAddressParsing() {
    val ipify = PublicAddress.parse("https://api.ipify.org?format=json", """{"ip":"203.0.113.9"}""")
    expectEq("ipify ip", ipify.ip, "203.0.113.9")
    expectEq("ipify family", ipify.family, "IPv4")
    expect("ipify ok", ipify.status == "ok" && ipify.error == null)

    val ipinfo = PublicAddress.parse("https://ipinfo.io/json", """{"ip":"2001:db8::1","org":"AS64500 Example ISP","country":"NL","city":"Amsterdam"}""")
    expectEq("ipinfo ipv6", ipinfo.family, "IPv6")
    expectEq("ipinfo org", ipinfo.org, "AS64500 Example ISP")
    expectEq("ipinfo city", ipinfo.city, "Amsterdam")

    val error = PublicAddress.parse("https://ipinfo.io/json", """{"error":"rate limited"}""")
    expect("error surfaced", error.ip == null && error.error == "rate limited")

    val plain = PublicAddress.parse("https://ifconfig.co/json", "198.51.100.7\n")
    expectEq("plain body ip", plain.ip, "198.51.100.7")

    expect("ip literal v4", PublicAddress.isIpLiteral("192.0.2.1"))
    expect("ip literal v6", PublicAddress.isIpLiteral("2001:db8::1"))
    expect("reject 999", !PublicAddress.isIpLiteral("999.1.1.1"))
    expect("reject word", !PublicAddress.isIpLiteral("not-an-ip"))
    expectEq("mask v4", PublicAddress.maskAddress("192.0.2.10"), "192.0.x.x")
    expectEq("hostOf", PublicAddress.hostOf("https://api.ipify.org/x?y=1"), "api.ipify.org")
}

private fun searchParsing() {
    val wiki = """["kotlin",["Kotlin (programming language)","Kotlin"],["A language.","An island."],["https://en.wikipedia.org/wiki/Kotlin_(programming_language)","https://en.wikipedia.org/wiki/Kotlin"]]"""
    val wikiHits = SearchService.parseWikipedia(wiki)
    expectEq("wiki hits", wikiHits.size, 2)
    expectEq("wiki first url", wikiHits[0].url, "https://en.wikipedia.org/wiki/Kotlin_(programming_language)")

    val wikiBadScheme = """["x",["A"],["s"],["http://insecure.example/"]]"""
    expect("wiki rejects http", SearchService.parseWikipedia(wikiBadScheme).isEmpty())

    val ddg = """{"Heading":"Kotlin","AbstractURL":"https://en.wikipedia.org/wiki/Kotlin","AbstractText":"Kotlin is a language.","RelatedTopics":[{"Text":"Docs","FirstURL":"https://kotlinlang.org/docs/"}]}"""
    val ddgHits = SearchService.parseDuckDuckGo(ddg)
    expectEq("ddg hits", ddgHits.size, 2)
    expectEq("ddg url", ddgHits[0].url, "https://en.wikipedia.org/wiki/Kotlin")

    expectEq("provider normalize", SearchService.normalizeProvider("wikipedia"), SearchService.PROVIDER_WIKIPEDIA)
    expectEq("provider fallback", SearchService.normalizeProvider("nope"), SearchService.PROVIDER_DUCKDUCKGO)
}

private fun discoveryParsing() {
    val body = """{"peers":[{"id":"peer-01","endpoint":"wss://peer01.example.com:9443/signal","lastSeen":"2026-12-12T00:00:00Z","capabilities":["voice","relay"]},{"id":"peer-02","endpoint":"tcp://198.51.100.2:7777","capabilities":["voice"]},{"id":"x","endpoint":"https://bad.example.com"}]}"""
    val peers = Discovery.parse(body)
    expectEq("peer count (short id dropped)", peers.size, 2)
    expectEq("peer sorted first", peers[0].id, "peer-01")
    expectEq("peer caps", peers[0].capabilities, listOf("voice", "relay"))
    expectEq("peer tcp endpoint", peers[1].endpoint, "tcp://198.51.100.2:7777")

    expect("array form", Discovery.parse("""[{"id":"abc","endpoint":"https://a.example.com/x"}]""").size == 1)
    expect("reject ws endpoint", Discovery.sanitizeEndpoint("ws://x.example.com/s") == null)
    expect("reject bad tcp port", Discovery.sanitizeEndpoint("tcp://x.example.com:0") == null)
    expect("accept https", Discovery.sanitizeEndpoint("https://a.example.com/x") != null)
    expect("reject control", Discovery.sanitizeEndpoint("https://a.example.com/\u0001") == null)

    var threw = false
    try { Discovery.parse("not json") } catch (_: Exception) { threw = true }
    expect("non-json throws", threw)
}

private fun voicePolicy() {
    val good = VoicePolicy.validate(
        "wss://operator.example.com/signal",
        "peer-01",
        "lobby",
        "Koronos Mobile",
        "stun:stun.l.google.com:19302\nturns:turn.example.com:5349?transport=tcp|user|cred"
    )
    expect("voice good ok", good is VoiceValidation.Ok)
    if (good is VoiceValidation.Ok) {
        expectEq("voice room", good.config.room, "lobby")
        expectEq("voice ice count", good.config.ice.size, 2)
        val json = VoicePolicy.toJsConfigJson(good.config)
        expect("js config contains operator", json.contains("wss://operator.example.com/signal"))
        expect("js config contains ice", json.contains("stun:stun.l.google.com:19302"))
        expect("js config no raw credentials leak into url", !json.contains("turn.example.com:5349?transport=tcp|user"))
    }

    val bad = VoicePolicy.validate("ws://operator.example.com/s", "x", "bad/room", "n", "turn:no-creds.example.com:3478")
    expect("voice bad invalid", bad is VoiceValidation.Invalid)
    if (bad is VoiceValidation.Invalid) {
        expect("voice bad has multiple errors", bad.errors.size >= 3, bad.errors.joinToString("; "))
    }

    val missing = VoicePolicy.validate("", "", "", "", "")
    expect("voice empty invalid", missing is VoiceValidation.Invalid)

    expect("requireConfigured empty", VoicePolicy.requireConfigured("", "", "").size >= 3)
    expect("requireConfigured ok", VoicePolicy.requireConfigured("wss://o.example.com/s", "peer-01", "stun:stun.l.google.com:19302").isEmpty())
}

private fun httpRefusal() {
    // No socket should be opened for a plain-http URL, so this is safe without a device or network.
    val result = HttpEngine.request("http://example.com/", NetworkConfig())
    expect("http refused", !result.ok && result.status == 0 && result.error == "refusing non-TLS URL")

    val badProxy = HttpEngine.request(
        "https://example.com/",
        NetworkConfig(proxyEnabled = true, proxyType = "SOCKS", proxyHost = "127.0.0.1", proxyPort = 1080, proxyUser = "u", proxyPass = "p")
    )
    expect("authenticated socks refused", !badProxy.ok && badProxy.error!!.contains("SOCKS"))

    val badPort = NetworkConfig(proxyEnabled = true, proxyHost = "h", proxyPort = 0)
    expect("proxy port validated", badPort.proxyProblem() != null)
    expect("proxy off ok", NetworkConfig().proxyProblem() == null)
}

private fun settingsValidation() {
    expect("default snapshot valid", SettingsSnapshot().problems().isEmpty())
    val bad = SettingsSnapshot(publicIpEndpoints = "http://insecure.example/\nnot a url")
    expect("bad endpoints flagged", bad.problems().size >= 2)
    val badProxy = SettingsSnapshot(proxyEnabled = true, proxyHost = "", proxyPort = "0")
    expect("bad proxy flagged", badProxy.problems().isNotEmpty())
    val emptyProbes = SettingsSnapshot(probes = "# nothing")
    expect("empty probes flagged", emptyProbes.problems().isNotEmpty())
    val discovery = SettingsSnapshot(discoveryEnabled = true, discoveryUrl = "http://x.example/")
    expect("http discovery flagged", discovery.problems().isNotEmpty())
    expectEq("network config port", SettingsSnapshot(proxyPort = "3128").networkConfig().proxyPort, 3128)
    expectEq("network config bad port", SettingsSnapshot(proxyPort = "abc").networkConfig().proxyPort, 0)
}

private fun logBus() {
    LogBus.clear()
    val counter = AtomicInteger()
    val listener: (String) -> Unit = { counter.incrementAndGet() }
    LogBus.subscribe(listener)
    LogBus.add("TEST", "password=secret123 token=abc")
    LogBus.add("TEST", "line two")
    val snap = LogBus.snapshot()
    expect("log has lines", snap.size == 2)
    expect("log redacts", snap.none { it.contains("secret123") || it.contains("token=abc") })
    expect("log listener fired", counter.get() == 2)
    LogBus.unsubscribe(listener)
    LogBus.add("TEST", "after unsubscribe")
    expect("log unsubscribed", counter.get() == 2)
    expect("log tail", LogBus.tail(1).contains("after unsubscribe"))
    LogBus.clear()
    expect("log cleared", LogBus.snapshot().isEmpty())
}

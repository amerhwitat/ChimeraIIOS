package com.amerhwitat.chimera.mobile

import java.text.SimpleDateFormat
import java.util.ArrayDeque
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Bounded, redacted in-memory log. Keeping secrets out of the buffer is deliberate: the log is
 * rendered in the UI and is also what users copy into bug reports.
 */
object LogBus {
    private const val MAX_LINES = 400
    private val lines = ArrayDeque<String>()
    private val listeners = CopyOnWriteArrayList<(String) -> Unit>()
    private val format = SimpleDateFormat("HH:mm:ss", Locale.US).apply { timeZone = TimeZone.getTimeZone("UTC") }

    @Synchronized
    fun add(tag: String, message: String) {
        val line = "${format.format(Date())}Z ${tag.take(12)} ${redact(message)}"
        while (lines.size >= MAX_LINES) lines.removeFirst()
        lines.addLast(line)
        val copy = listeners.toList()
        for (listener in copy) {
            try { listener(line) } catch (_: Exception) { }
        }
    }

    @Synchronized
    fun snapshot(): List<String> = lines.toList()

    @Synchronized
    fun clear() {
        lines.clear()
    }

    fun subscribe(listener: (String) -> Unit) {
        listeners.addIfAbsent(listener)
    }

    fun unsubscribe(listener: (String) -> Unit) {
        listeners.remove(listener)
    }

    fun tail(count: Int): String = synchronized(this) {
        lines.toList().takeLast(count.coerceIn(1, MAX_LINES)).joinToString("\n")
    }
}

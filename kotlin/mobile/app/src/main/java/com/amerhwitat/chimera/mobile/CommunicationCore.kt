package com.amerhwitat.chimera.mobile

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.hardware.camera2.CameraManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import java.security.MessageDigest
import java.util.concurrent.ConcurrentHashMap

/**
 * Non-WebRTC helpers kept from the original scaffold.
 *
 * Live voice now goes through [VoiceConnectActivity] and the browser RTCPeerConnection stack, so
 * these types are not wired into the UI. They are retained because they compile without AndroidX
 * and document the intended message/sequence and PCM paths for future native work.
 */

data class ChatEvent(
    val conversationId: String,
    val senderId: String,
    val sequence: Long,
    val text: String,
    val sha256: String
)

object ConversationSync {
    private val seen = ConcurrentHashMap<String, Long>()

    fun accept(event: ChatEvent): Boolean {
        val digest = MessageDigest.getInstance("SHA-256").digest(event.text.toByteArray())
        val hash = digest.joinToString("") { "%02x".format(it) }
        if (hash != event.sha256) return false
        val key = "${event.conversationId}:${event.senderId}"
        val previous = seen[key] ?: -1L
        if (event.sequence <= previous) return false
        seen[key] = event.sequence
        return true
    }
}

data class MediaCapabilities(val microphone: Boolean, val speaker: Boolean, val camera: Boolean) {
    companion object {
        fun detect(context: Context): MediaCapabilities {
            val mic = context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
            val cam = context.checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
            val manager = context.getSystemService(Context.CAMERA_SERVICE) as? CameraManager
            val hasCamera = try {
                manager != null && manager.cameraIdList.isNotEmpty()
            } catch (_: Exception) {
                false
            }
            return MediaCapabilities(
                microphone = mic,
                speaker = context.getSystemService(Context.AUDIO_SERVICE) != null,
                camera = cam && hasCamera
            )
        }
    }
}

class PcmVoiceEngine {
    private var record: AudioRecord? = null
    private var track: AudioTrack? = null

    fun start(rate: Int = 48000) {
        val buffer = AudioRecord.getMinBufferSize(rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        if (buffer <= 0) return
        record = AudioRecord(
            MediaRecorder.AudioSource.VOICE_COMMUNICATION,
            rate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            buffer
        )
        track = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setSampleRate(rate)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build()
            )
            .setBufferSizeInBytes(buffer)
            .build()
        record?.startRecording()
        track?.play()
    }

    fun stop() {
        record?.stop()
        record?.release()
        record = null
        track?.stop()
        track?.release()
        track = null
    }
}

interface RealtimeMediaTransport {
    fun sendAudio(frame: ByteArray)
    fun sendVideo(frame: ByteArray)
    fun close()
}

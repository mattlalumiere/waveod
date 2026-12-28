package io.github.mattlalumiere.waveod

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.Inet4Address
import java.util.concurrent.Executors

/** what Python calls with each event, from any of its threads */
fun interface Events {
    fun event(json: String)
}

/**
 * The page's `bridge` and `scan` calls, the same ones ios/Waveod/Computer.swift and ServerScan.swift answer
 * (specs/007-android-app/contracts/bridge.md). The computer is spoken to in Python (android_host.py); the
 * credentials and the network are Android's business.
 */
class Shell(
    private val context: Context,
    private val onEvent: (String) -> Unit,
    private val onAppearance: (light: Boolean) -> Unit,
) {
    private val main = Handler(Looper.getMainLooper())
    private val credentials = Credentials(context)
    private val ordered = Executors.newSingleThreadExecutor()       // connect, disconnect, status: in order, quick
    private val workers = Executors.newCachedThreadPool()           // the rest wait on the network
    private var next = 0

    private val python: PyObject by lazy {
        if (!Python.isStarted()) Python.start(AndroidPlatform(context.applicationContext))
        Python.getInstance().getModule("android_host").also {
            it.callAttr("start", Events { json -> main.post { onEvent(json) } })
        }
    }

    /** connects to the saved computer: at start, and back from sleep, when the old connection is usually dead */
    fun connect() {
        ordered.execute {
            credentials.load()?.let { call("connect", JSONArray().put(JSONObject(it))) }
        }
    }

    /** one message from the page; `answer` gets {value} or {error} on the main thread */
    fun message(to: String, body: JSONObject, answer: (JSONObject) -> Unit) {
        val name = body.optString("name")
        val pool = if (to == "bridge" && name == "status") ordered else workers
        pool.execute {
            val reply = try {
                when (to) {
                    "bridge" -> JSONObject().put("value", bridge(name, body.optJSONArray("args") ?: JSONArray()))
                    "scan" -> JSONObject().put("value", scan(body))
                    else -> JSONObject().put("error", "refused")
                }
            } catch (e: Exception) {
                JSONObject().put("error", e.message ?: e.javaClass.simpleName)
            }
            main.post { answer(reply) }
        }
    }

    /** {ok, result | code, message} */
    private fun bridge(name: String, args: JSONArray): JSONObject = when (name) {
        "appearance" -> {
            val light = args.optBoolean(0)
            main.post { onAppearance(light) }
            ok()
        }
        "pair" -> pair(args)
        "set_port" -> {
            val saved = JSONObject(requireNotNull(credentials.load()) { "refused" })
            val port = args.optInt(0)
            require(port in 1..65535) { "refused" }
            saved.put("port", port)
            check(credentials.save(saved.toString())) { "Keystore" }
            call("connect", JSONArray().put(saved))
        }
        "reconnect" -> {
            connect()
            ok()
        }
        "forget" -> {
            credentials.delete()
            call("disconnect", JSONArray())
        }
        "call" -> studio(args)
        "open_url" -> {                                     // [url]: a web page, in the browser
            val url = Uri.parse(args.optString(0))
            require(url.scheme?.lowercase() in setOf("http", "https")) { "refused" }
            main.post { open(url) }
            ok()
        }
        else -> {
            require(name in PASSED) { "refused" }
            call(name, args)
        }
    }

    /**
     * [operation, args]: Studio's own page. This app has no file picker yet, so a call that would open or save a file
     * is refused, which the page says in its own words, rather than done without one.
     */
    private fun studio(args: JSONArray): JSONObject {
        if (args.optString(0) in PICKERS) return noFiles()
        val reply = call("call", args)
        val saved = reply.optJSONArray("saved") ?: return reply
        // what the computer saved came here, where nothing can reach it: it is removed, and the call has failed
        for (i in 0 until saved.length()) File(saved.getString(i)).let { it.delete(); it.parentFile?.delete() }
        return noFiles()
    }

    private fun noFiles() = JSONObject().put("ok", false).put("code", "remote.not_allowed").put("message", "files")

    private fun open(url: Uri) {
        try {
            context.startActivity(Intent(Intent.ACTION_VIEW, url).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: ActivityNotFoundException) {
            // no browser: nothing to open it with
        }
    }

    private fun pair(args: JSONArray): JSONObject {
        require(args.length() == 3) { "refused" }           // [host, port, secure]
        val reply = call("pair", JSONArray().put(args[0]).put(args[1]).put(args[2]).put(deviceName()))
        if (!reply.optBoolean("ok")) return reply
        val got = reply.getJSONObject("result")
        reply.put("result", JSONObject.NULL)                // the token stays out of the page
        if (!credentials.save(got.toString())) {
            return JSONObject().put("ok", false).put("code", "error").put("message", "Keystore")
        }
        call("connect", JSONArray().put(got))
        return reply
    }

    private fun call(name: String, args: JSONArray): JSONObject {
        val id = synchronized(this) { ++next }
        val line = JSONObject().put("id", id).put("name", name).put("args", args).toString()
        return JSONObject(python.callAttr("handle", line).toString())
    }

    private fun scan(body: JSONObject): JSONArray {
        val typed = if (body.isNull("host")) null else body.optString("host").ifEmpty { null }
        val found = python.callAttr(
            "scan", ownAddress(), body.optInt("port", 47815), body.optBoolean("tls", true), typed,
        ).toString()
        return JSONArray(found)
    }

    /** this device's IPv4 address on Wi-Fi or Ethernet, or empty: mobile data is never scanned */
    private fun ownAddress(): String {
        val manager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        @Suppress("DEPRECATION")
        for (network in manager.allNetworks) {
            val capabilities = manager.getNetworkCapabilities(network) ?: continue
            if (!capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) &&
                !capabilities.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)
            ) {
                continue
            }
            val address = manager.getLinkProperties(network)?.linkAddresses
                ?.map { it.address }?.firstOrNull { it is Inet4Address && it.isSiteLocalAddress }
            if (address != null) return address.hostAddress.orEmpty()
        }
        return ""
    }

    /** what the computer shows when it asks to allow this device */
    private fun deviceName(): String =
        Settings.Global.getString(context.contentResolver, Settings.Global.DEVICE_NAME) ?: Build.MODEL

    private fun ok() = JSONObject().put("ok", true)

    private companion object {
        /** what goes to Python as it is; `connect` is never the page's to call */
        val PASSED = setOf("status", "presets", "block", "load", "edit", "run_action")

        /** the calls that open a file dialog (ios/Waveod/Files.swift picks the files there) */
        val PICKERS = setOf(
            "pick_preset", "pick_backup", "pick_firmware", "pick_dump", "pick_nam", "pick_ir", "pick_midi",
            "pick_modules", "favorite_import", "theme_open",
        )
    }
}

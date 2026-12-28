package io.github.mattlalumiere.waveod

import android.app.Activity
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.concurrent.thread

/** what the Python trial calls to show progress */
fun interface Reporter {
    fun say(text: String)
}

/**
 * Trial screen (tasks T005 and T006, and the read-only cable trial of T009): does Python start on a phone, do Studio's modules import, and can it read a
 * server's certificate? None of that touches a pedal. The button reads from a pedal on the cable and changes nothing
 * on it; the tablet's one USB socket is then taken, so the report is also kept in the file `cable-trial.txt`. To try the certificate, pass where a TLS server listens:
 * `adb shell am start -n io.github.mattlalumiere.waveod/.MainActivity --es host 127.0.0.1 --ei port 47999`
 */
class MainActivity : Activity() {
    private companion object {
        const val READS = 5000

        /** one trial at a time, also when Android recreates the screen while one still holds the pedal */
        @Volatile
        var reading = false
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val view = TextView(this).apply {
            textSize = 16f
            text = "Starting Python..."
        }
        val button = Button(this).apply {
            text = "Read the pedal (changes nothing)"
            isEnabled = false
        }
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 96, 48, 48)
            addView(button)
            addView(view)
        }
        // Android 15 draws under the system bars unless the root view keeps clear of them
        setContentView(ScrollView(this).apply {
            fitsSystemWindows = true
            addView(column)
        })
        button.setOnClickListener {
            if (reading) {
                view.text = "A trial is still running. Close the app from the recent apps list to stop it."
                return@setOnClickListener
            }
            reading = true
            button.isEnabled = false
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            view.text = "Opening the pedal..."
            thread {
                val report = try {
                    val reporter = Reporter { text -> runOnUiThread { view.text = text } }
                    Python.getInstance().getModule("trial")
                        .callAttr("cable", applicationContext, READS, reporter).toString()
                } catch (e: Throwable) {
                    "FAILED: $e"
                }
                reading = false
                val stamp = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(Date())
                File(filesDir, "cable-trial.txt").appendText("== $stamp\n$report\n")
                report.lines().forEach { Log.i("waveodTrial", it) }
                runOnUiThread {
                    view.text = report
                    button.isEnabled = true
                    window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                }
            }
        }

        val host = intent.getStringExtra("host").orEmpty()
        val port = intent.getIntExtra("port", 0)
        thread {
            val report = try {
                val began = SystemClock.elapsedRealtime()
                if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
                val started = SystemClock.elapsedRealtime() - began
                val result = Python.getInstance().getModule("trial").callAttr("run", host, port).toString()
                val bridge = Python.getInstance().getModule("trial")
                    .callAttr("bridge_check", applicationContext, Reporter { }).toString()
                "Python started in $started ms\n$result\n$bridge"
            } catch (e: Throwable) {
                "FAILED: $e"
            }
            report.lines().forEach { Log.i("waveodTrial", it) }
            runOnUiThread {
                view.text = report
                button.isEnabled = Python.isStarted()
            }
        }
    }
}

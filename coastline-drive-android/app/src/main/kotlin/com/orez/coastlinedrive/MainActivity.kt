package com.orez.coastlinedrive

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.opengl.GLSurfaceView
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import java.util.Locale

class MainActivity : Activity() {
    private lateinit var game: CoastlineSurface
    private lateinit var hud: TextView
    private val handler = Handler(Looper.getMainLooper())
    private val hudTick = object : Runnable {
        override fun run() {
            if (::game.isInitialized && ::hud.isInitialized) {
                hud.text = String.format(Locale.US, "%03d KM/H     %s", game.renderer.speedKmh.toInt(), game.renderer.driveMode)
            }
            handler.postDelayed(this, 150)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        hideSystemUi()

        val root = FrameLayout(this)
        game = CoastlineSurface(this)
        root.addView(game, FrameLayout.LayoutParams(-1, -1))

        hud = TextView(this).apply {
            text = "000 KM/H     FREE DRIVE"
            setTextColor(Color.WHITE)
            textSize = 15f
            typeface = Typeface.create("sans-serif-medium", Typeface.BOLD)
            letterSpacing = .12f
            setPadding(dp(18), dp(13), dp(18), dp(13))
            background = panel(0x99091B22.toInt(), 18)
        }
        root.addView(hud, FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.CENTER_HORIZONTAL).apply {
            topMargin = dp(16)
        })

        val controls = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(16), dp(8), dp(16), dp(18))
        }
        val left = controlButton("◀", "STEER")
        val right = controlButton("▶", "STEER")
        val brake = controlButton("BRAKE", "BRAKE")
        val gas = controlButton("ACCEL", "GAS")
        controls.addView(left, buttonParams())
        controls.addView(right, buttonParams())
        val spacer = View(this)
        controls.addView(spacer, LinearLayout.LayoutParams(0, 1, 1f))
        controls.addView(brake, buttonParams())
        controls.addView(gas, buttonParams())
        root.addView(controls, FrameLayout.LayoutParams(-1, dp(92), Gravity.BOTTOM))

        bindHold(left, { game.renderer.left = true }, { game.renderer.left = false })
        bindHold(right, { game.renderer.right = true }, { game.renderer.right = false })
        bindHold(brake, { game.renderer.brake = true }, { game.renderer.brake = false })
        bindHold(gas, { game.renderer.throttle = true }, { game.renderer.throttle = false })

        val hint = TextView(this).apply {
            text = "HOLD ACCEL TO DRIVE  •  HOLD LEFT / RIGHT TO STEER"
            setTextColor(0xDDEAF0E8.toInt())
            textSize = 10f
            letterSpacing = .12f
            gravity = Gravity.CENTER
        }
        root.addView(hint, FrameLayout.LayoutParams(-1, dp(28), Gravity.BOTTOM).apply {
            bottomMargin = dp(100)
        })

        setContentView(root)
        handler.post(hudTick)
    }

    private fun controlButton(label: String, kind: String) = TextView(this).apply {
        text = label
        gravity = Gravity.CENTER
        textSize = if (label.length <= 2) 23f else 12f
        letterSpacing = .08f
        typeface = Typeface.create("sans-serif", Typeface.BOLD)
        setTextColor(Color.WHITE)
        background = panel(if (kind == "GAS") 0xCCB96F38.toInt() else 0xCC102B35.toInt(), 16)
        isClickable = true
        isFocusable = true
    }

    private fun bindHold(view: View, down: () -> Unit, up: () -> Unit) {
        view.setOnTouchListener { v, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> { down(); v.alpha = .72f; true }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_POINTER_UP -> {
                    up(); v.alpha = 1f; true
                }
                else -> true
            }
        }
    }

    private fun buttonParams() = LinearLayout.LayoutParams(dp(76), dp(64)).apply {
        marginStart = dp(5); marginEnd = dp(5)
    }

    private fun panel(color: Int, radius: Int) = GradientDrawable().apply {
        setColor(color)
        cornerRadius = dp(radius).toFloat()
        setStroke(dp(1), 0x66FFFFFF)
    }

    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()

    private fun hideSystemUi() {
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = (
            View.SYSTEM_UI_FLAG_FULLSCREEN or
            View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
            View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
            View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
            View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or
            View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
        )
    }

    override fun onResume() {
        super.onResume()
        if (::game.isInitialized) game.onResume()
        if (::hud.isInitialized) handler.post(hudTick)
    }

    override fun onPause() {
        handler.removeCallbacks(hudTick)
        if (::game.isInitialized) game.onPause()
        super.onPause()
    }
}

private class CoastlineSurface(activity: Activity) : GLSurfaceView(activity) {
    val renderer = CoastlineRenderer()
    init {
        setEGLContextClientVersion(2)
        setEGLConfigChooser(8, 8, 8, 16, 0, 0)
        preserveEGLContextOnPause = false
        setRenderer(renderer)
        renderMode = RENDERMODE_CONTINUOUSLY
    }
}

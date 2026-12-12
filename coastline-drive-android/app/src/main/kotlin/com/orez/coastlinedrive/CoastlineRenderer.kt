package com.orez.coastlinedrive

import android.opengl.GLES20
import android.opengl.GLSurfaceView
import android.opengl.Matrix
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import javax.microedition.khronos.egl.EGLConfig
import javax.microedition.khronos.opengles.GL10
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

internal class CoastlineRenderer : GLSurfaceView.Renderer {
    @Volatile var throttle = false
    @Volatile var brake = false
    @Volatile var left = false
    @Volatile var right = false
    @Volatile var speedKmh = 0f
        private set
    @Volatile var driveMode = "FREE DRIVE"
        private set

    private var program = 0
    private var aPosition = 0
    private var uMvp = 0
    private var uColor = 0
    private val projection = FloatArray(16)
    private val view = FloatArray(16)
    private val vp = FloatArray(16)
    private val model = FloatArray(16)
    private val mvp = FloatArray(16)
    private var width = 1
    private var height = 1
    private var lastFrame = 0L
    private var travel = 0f
    private var carX = 0f
    private var steering = 0f
    private var speed = 0f
    private var qualityStep = 1
    private var fpsClock = 0f
    private var fpsFrames = 0
    private lateinit var cube: FloatBuffer
    private lateinit var road: FloatBuffer
    private lateinit var roadEdges: FloatBuffer
    private lateinit var roadDashes: FloatBuffer
    private lateinit var promenade: FloatBuffer
    private lateinit var buildingFacade: FloatBuffer
    private lateinit var plane: FloatBuffer
    private lateinit var frond: FloatBuffer

    private val vertexShader = """
        uniform mat4 uMvp;
        attribute vec3 aPosition;
        void main() { gl_Position = uMvp * vec4(aPosition, 1.0); }
    """.trimIndent()
    private val fragmentShader = """
        precision mediump float;
        uniform vec4 uColor;
        void main() { gl_FragColor = uColor; }
    """.trimIndent()

    override fun onSurfaceCreated(gl: GL10?, config: EGLConfig?) {
        GLES20.glClearColor(0.42f, 0.67f, 0.73f, 1f)
        GLES20.glEnable(GLES20.GL_DEPTH_TEST)
        GLES20.glDepthFunc(GLES20.GL_LEQUAL)
        GLES20.glDisable(GLES20.GL_CULL_FACE)
        GLES20.glEnable(GLES20.GL_BLEND)
        GLES20.glBlendFunc(GLES20.GL_SRC_ALPHA, GLES20.GL_ONE_MINUS_SRC_ALPHA)
        program = linkProgram(vertexShader, fragmentShader)
        aPosition = GLES20.glGetAttribLocation(program, "aPosition")
        uMvp = GLES20.glGetUniformLocation(program, "uMvp")
        uColor = GLES20.glGetUniformLocation(program, "uColor")
        cube = buffer(floatArrayOf(
            -.5f,-.5f,-.5f, .5f,-.5f,-.5f, .5f,.5f,-.5f, -.5f,-.5f,-.5f, .5f,.5f,-.5f, -.5f,.5f,-.5f,
            -.5f,-.5f,.5f, .5f,.5f,.5f, .5f,-.5f,.5f, -.5f,-.5f,.5f, -.5f,.5f,.5f, .5f,.5f,.5f,
            -.5f,-.5f,-.5f, -.5f,.5f,-.5f, -.5f,.5f,.5f, -.5f,-.5f,-.5f, -.5f,.5f,.5f, -.5f,-.5f,.5f,
            .5f,-.5f,-.5f, .5f,-.5f,.5f, .5f,.5f,.5f, .5f,-.5f,-.5f, .5f,.5f,.5f, .5f,.5f,-.5f,
            -.5f,.5f,-.5f, .5f,.5f,-.5f, .5f,.5f,.5f, -.5f,.5f,-.5f, .5f,.5f,.5f, -.5f,.5f,.5f,
            -.5f,-.5f,-.5f, -.5f,-.5f,.5f, .5f,-.5f,.5f, -.5f,-.5f,-.5f, .5f,-.5f,.5f, .5f,-.5f,-.5f
        ))
        road = buildRoad()
        roadEdges = buildRoadEdges()
        roadDashes = buildRoadDashes()
        promenade = buildPromenade()
        buildingFacade = buildBuildingFacade()
        plane = buffer(floatArrayOf(-.5f,0f,-.5f, .5f,0f,-.5f, .5f,0f,.5f, -.5f,0f,-.5f, .5f,0f,.5f, -.5f,0f,.5f))
        frond = buildPalmFronds()
    }

    override fun onSurfaceChanged(gl: GL10?, w: Int, h: Int) {
        width = max(1, w); height = max(1, h)
        GLES20.glViewport(0, 0, width, height)
        Matrix.perspectiveM(projection, 0, 62f, width.toFloat() / height, .1f, 260f)
    }

    override fun onDrawFrame(gl: GL10?) {
        val now = System.nanoTime()
        val dt = if (lastFrame == 0L) 0.016f else min(.05f, (now - lastFrame) / 1_000_000_000f)
        lastFrame = now
        update(dt)
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT or GLES20.GL_DEPTH_BUFFER_BIT)
        GLES20.glUseProgram(program)
        val center = roadCenter(travel + 2f)
        val cameraX = carX * .82f + center * .18f
        Matrix.setLookAtM(view, 0, cameraX, 5.1f, travel + 15.5f, cameraX + steering * .9f, .1f, travel - 19f, 0f, 1f, 0f)
        Matrix.multiplyMM(vp, 0, projection, 0, view, 0)

        drawMesh(plane, -72f, -.48f, travel - 82f, 190f, .1f, 240f, floatArrayOf(.08f,.39f,.48f,1f))
        drawMesh(plane, 35f, -.43f, travel - 80f, 90f, .1f, 240f, floatArrayOf(.77f,.68f,.48f,1f))
        drawMesh(plane, 48f, -.34f, travel - 82f, 95f, .1f, 240f, floatArrayOf(.22f,.39f,.25f,1f))
        drawMesh(road, 0f, 0f, 0f, 1f, 1f, 1f, floatArrayOf(.16f,.18f,.18f,1f))
        drawRoadEdges()
        drawDashes()
        drawMesh(promenade, 0f, 0f, 0f, 1f, 1f, 1f, floatArrayOf(.53f,.49f,.40f,1f))
        drawCoastalProps()
        drawCar()
        drawLighthouse()
        trackPerformance(dt)
    }

    private fun update(dt: Float) {
        val accel = if (throttle) 25f else 0f
        val decel = if (brake) 42f else 3.8f
        speed = (speed + (accel - decel) * dt).coerceIn(0f, 48f)
        steering += (((if (right) 1f else 0f) - (if (left) 1f else 0f)) - steering) * min(1f, dt * 5.5f)
        travel += speed * dt * .34f
        val target = roadCenter(travel + 2f) + steering * (1.8f + speed * .045f)
        carX += (target - carX) * min(1f, dt * 3.8f)
        speedKmh = speed * 2.15f
    }

    private fun trackPerformance(dt: Float) {
        fpsClock += dt; fpsFrames++
        if (fpsClock >= 2f) {
            val fps = fpsFrames / fpsClock
            qualityStep = when {
                fps < 28f -> 3
                fps < 38f -> 2
                else -> 1
            }
            fpsClock = 0f; fpsFrames = 0
        }
    }

    private fun drawCoastalProps() {
        for (i in 0 until 18 step qualityStep) {
            val z = -12f - i * 10.5f
            val worldZ = z + travel
            val cx = roadCenter(worldZ)
            val side = if (i % 2 == 0) 1f else -1f
            val palmX = cx + side * (11f + (i % 3) * 1.2f)
            drawPalm(palmX, worldZ, 1f + (i % 4) * .12f)
            if (side > 0f && i % 3 == 0) {
                drawBuilding(cx + 20f, worldZ - 3f, 1f + (i % 2) * .25f)
            }
            if (i % 4 == 0) drawStreetLamp(cx - side * 8.5f, worldZ)
        }
        // The promenade retaining wall is pre-batched into a single static mesh.
    }

    private fun drawPalm(x: Float, z: Float, scale: Float) {
        drawBox(x, 1.45f * scale, z, .32f * scale, 2.9f * scale, .34f * scale, .43f,.31f,.19f)
        val crownY = 2.9f * scale
        val leafColors = arrayOf(
            floatArrayOf(.12f,.37f,.20f,1f),
            floatArrayOf(.17f,.48f,.25f,1f),
            floatArrayOf(.24f,.53f,.28f,1f)
        )
        drawMesh(frond, x, crownY, z, scale, scale, scale, leafColors[1])
    }

    private fun drawBuilding(x: Float, z: Float, scale: Float) {
        drawBox(x, 2.2f * scale, z, 5.6f * scale, 4.4f * scale, 5.2f * scale, .78f,.70f,.57f)
        drawBox(x, 4.45f * scale, z, 5.9f * scale, .22f, 5.5f * scale, .38f,.31f,.25f)
        drawMesh(buildingFacade, x, 2.2f * scale, z - 2.68f * scale, 5.6f * scale, 4.4f * scale, .08f * scale, floatArrayOf(.17f,.31f,.37f,1f))
    }

    private fun drawStreetLamp(x: Float, z: Float) {
        drawBox(x, 2.1f, z, .12f, 4.2f, .12f, .16f,.19f,.18f)
        drawBox(x + .48f, 4.1f, z, 1.05f, .09f, .09f, .17f,.20f,.19f)
        drawBox(x + .88f, 3.98f, z, .3f, .18f, .3f, .96f,.79f,.46f)
    }

    private fun drawRoadEdges() {
        drawMesh(roadEdges, 0f, 0f, 0f, 1f, 1f, 1f, floatArrayOf(.72f,.69f,.58f,1f))
    }

    private fun drawDashes() {
        drawMesh(roadDashes, 0f, 0f, 0f, 1f, 1f, 1f, floatArrayOf(.88f,.84f,.69f,1f))
    }

    private fun drawCar() {
        val z = travel + 2f
        drawBox(carX, .62f, z, 2.15f, .56f, 4.05f, .72f,.16f,.10f)
        drawBox(carX, 1.03f, z - .15f, 1.62f, .62f, 2.05f, .78f,.20f,.12f)
        drawBox(carX, 1.10f, z - 1.22f, 1.42f, .42f, .08f, .10f,.22f,.27f)
        drawBox(carX, 1.10f, z + .88f, 1.42f, .42f, .08f, .10f,.22f,.27f)
        for (side in listOf(-1f, 1f)) for (front in listOf(-1f, 1f)) {
            drawBox(carX + side * 1.08f, .42f, z + front * 1.32f, .24f, .65f, .78f, .045f,.05f,.05f)
        }
        drawBox(carX - .68f, .66f, z - 2.05f, .35f, .18f, .08f, 1f,.83f,.54f)
        drawBox(carX + .68f, .66f, z - 2.05f, .35f, .18f, .08f, 1f,.83f,.54f)
    }

    private fun drawLighthouse() {
        val x = roadCenter(travel - 75f) + 25f
        val z = travel - 75f
        drawBox(x, 3.1f, z, 3.4f, 6.2f, 3.4f, .88f,.83f,.70f)
        drawBox(x, 6.3f, z, 3.65f, .5f, 3.65f, .72f,.18f,.13f)
        drawBox(x, 7.0f, z, 2.35f, .9f, 2.35f, .15f,.22f,.25f)
        drawBox(x, 7.6f, z, 2.65f, .18f, 2.65f, .91f,.79f,.54f)
    }

    private fun buildRoad(): FloatBuffer {
        val data = ArrayList<Float>(240 * 6 * 3)
        var z = -4000f
        while (z < 4000f) {
            val x1 = roadCenter(z); val x2 = roadCenter(z + 3f)
            val l1 = x1 - 3.5f; val r1 = x1 + 3.5f
            val l2 = x2 - 3.5f; val r2 = x2 + 3.5f
            addTri(data, l1,0f,z, r1,0f,z, r2,0f,z+3f)
            addTri(data, l1,0f,z, r2,0f,z+3f, l2,0f,z+3f)
            z += 3f
        }
        return buffer(data.toFloatArray())
    }

    private fun buildRoadEdges(): FloatBuffer {
        val out = ArrayList<Float>(90000)
        var z = -4000f
        while (z < 4000f) {
            val x1 = roadCenter(z); val x2 = roadCenter(z + 3f)
            for (side in listOf(-1f, 1f)) {
                val a1 = x1 + side * 3.62f; val a2 = x2 + side * 3.62f
                addQuad(out, a1,.025f,z, a1 + side*.18f,.025f,z, a2 + side*.18f,.025f,z+3f, a2,.025f,z+3f)
            }
            z += 3f
        }
        return buffer(out.toFloatArray())
    }

    private fun buildRoadDashes(): FloatBuffer {
        val out = ArrayList<Float>(24000)
        var z = -4000f
        while (z < 4000f) {
            val x1 = roadCenter(z)
            addQuad(out, x1-.065f,.026f,z, x1+.065f,.026f,z, x1+.065f,.026f,z+4.1f, x1-.065f,.026f,z+4.1f)
            z += 10f
        }
        return buffer(out.toFloatArray())
    }

    private fun buildPromenade(): FloatBuffer {
        val out = ArrayList<Float>(100000)
        var z = -4000f
        while (z < 4000f) {
            val x1 = roadCenter(z) - 9.3f
            val x2 = roadCenter(z + 4f) - 9.3f
            addQuad(out, x1,.02f,z, x2,.02f,z+4f, x2,.58f,z+4f, x1,.58f,z)
            addQuad(out, x1-.10f,.66f,z, x2-.10f,.66f,z+4f, x2+.02f,.66f,z+4f, x1+.02f,.66f,z)
            z += 4f
        }
        return buffer(out.toFloatArray())
    }

    private fun buildBuildingFacade(): FloatBuffer {
        val out = ArrayList<Float>(600)
        for (floor in 0..2) for (column in -1..1) {
            val x = column * .275f
            val y = -.18f + floor * .245f
            addQuad(out, x-.07f,y-.075f,0f, x+.07f,y-.075f,0f, x+.07f,y+.075f,0f, x-.07f,y+.075f,0f)
        }
        addQuad(out, -.10f,-.48f,0f, .10f,-.48f,0f, .10f,-.22f,0f, -.10f,-.22f,0f)
        return buffer(out.toFloatArray())
    }

    private fun buildPalmFronds(): FloatBuffer {
        val out = ArrayList<Float>(200)
        for (i in 0 until 8) {
            val angle = i * (PI.toFloat() / 4f)
            val dx = cos(angle); val dz = sin(angle)
            addTri(out, 0f,0f,0f, dx*2.15f,-.38f*1f,dz*2.15f, dx*.55f-dz*.55f,.02f,dz*.55f+dx*.55f)
        }
        return buffer(out.toFloatArray())
    }

    private fun addQuad(out: MutableList<Float>, ax: Float, ay: Float, az: Float, bx: Float, by: Float, bz: Float, cx: Float, cy: Float, cz: Float, dx: Float, dy: Float, dz: Float) {
        addTri(out, ax,ay,az, bx,by,bz, cx,cy,cz)
        addTri(out, ax,ay,az, cx,cy,cz, dx,dy,dz)
    }

    private fun roadCenter(z: Float) = sin(z * .025f) * 4.2f + sin(z * .009f) * 2.1f

    private fun drawBox(x: Float, y: Float, z: Float, sx: Float, sy: Float, sz: Float, r: Float, g: Float, b: Float) {
        drawMesh(cube, x, y, z, sx, sy, sz, floatArrayOf(r,g,b,1f))
    }

    private fun drawMesh(mesh: FloatBuffer, x: Float, y: Float, z: Float, sx: Float, sy: Float, sz: Float, color: FloatArray) {
        Matrix.setIdentityM(model, 0)
        Matrix.translateM(model, 0, x, y, z)
        Matrix.scaleM(model, 0, sx, sy, sz)
        Matrix.multiplyMM(mvp, 0, vp, 0, model, 0)
        GLES20.glUniformMatrix4fv(uMvp, 1, false, mvp, 0)
        GLES20.glUniform4fv(uColor, 1, color, 0)
        mesh.position(0)
        GLES20.glEnableVertexAttribArray(aPosition)
        GLES20.glVertexAttribPointer(aPosition, 3, GLES20.GL_FLOAT, false, 12, mesh)
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, mesh.limit() / 3)
    }

    private fun drawTriangle(ax: Float, ay: Float, az: Float, bx: Float, by: Float, bz: Float, cx: Float, cy: Float, cz: Float, color: FloatArray) {
        val tri = buffer(floatArrayOf(ax,ay,az,bx,by,bz,cx,cy,cz))
        Matrix.setIdentityM(model, 0)
        Matrix.translateM(model, 0, 0f, 0f, 0f)
        Matrix.multiplyMM(mvp, 0, vp, 0, model, 0)
        GLES20.glUniformMatrix4fv(uMvp, 1, false, mvp, 0)
        GLES20.glUniform4fv(uColor, 1, color, 0)
        GLES20.glEnableVertexAttribArray(aPosition)
        GLES20.glVertexAttribPointer(aPosition, 3, GLES20.GL_FLOAT, false, 12, tri)
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, 3)
    }

    private fun buffer(data: FloatArray): FloatBuffer {
        val byteBuffer = ByteBuffer.allocateDirect(data.size * 4).order(ByteOrder.nativeOrder())
        return byteBuffer.asFloatBuffer().apply { put(data); position(0) }
    }

    private fun addTri(out: MutableList<Float>, ax: Float, ay: Float, az: Float, bx: Float, by: Float, bz: Float, cx: Float, cy: Float, cz: Float) {
        out.add(ax);out.add(ay);out.add(az);out.add(bx);out.add(by);out.add(bz);out.add(cx);out.add(cy);out.add(cz)
    }

    private fun compile(type: Int, source: String): Int {
        val shader = GLES20.glCreateShader(type)
        GLES20.glShaderSource(shader, source)
        GLES20.glCompileShader(shader)
        val status = IntArray(1)
        GLES20.glGetShaderiv(shader, GLES20.GL_COMPILE_STATUS, status, 0)
        if (status[0] == 0) {
            val log = GLES20.glGetShaderInfoLog(shader)
            GLES20.glDeleteShader(shader)
            throw IllegalStateException("Shader compilation failed: $log")
        }
        return shader
    }

    private fun linkProgram(vertex: String, fragment: String): Int {
        val vs = compile(GLES20.GL_VERTEX_SHADER, vertex)
        val fs = compile(GLES20.GL_FRAGMENT_SHADER, fragment)
        val p = GLES20.glCreateProgram()
        GLES20.glAttachShader(p, vs); GLES20.glAttachShader(p, fs); GLES20.glLinkProgram(p)
        val status = IntArray(1)
        GLES20.glGetProgramiv(p, GLES20.GL_LINK_STATUS, status, 0)
        if (status[0] == 0) throw IllegalStateException("Program link failed: " + GLES20.glGetProgramInfoLog(p))
        GLES20.glDeleteShader(vs); GLES20.glDeleteShader(fs)
        return p
    }
}

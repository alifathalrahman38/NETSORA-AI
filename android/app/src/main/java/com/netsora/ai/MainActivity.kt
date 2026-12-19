package com.netsora.ai

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.net.wifi.WifiManager
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject
import java.net.InetAddress
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class MainActivity : Activity() {
    private lateinit var web: WebView
    private val pool = Executors.newFixedThreadPool(48)
    private val appUrl = "https://alifathalrahman38.github.io/NETSORA-AI/"

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.allowFileAccess = false
        web.settings.allowContentAccess = false
        web.webChromeClient = WebChromeClient()
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, url: String): Boolean = !url.startsWith(appUrl)
        }
        web.addJavascriptInterface(NativeBridge(this), "NetsoraNative")
        setContentView(web)
        web.loadUrl(appUrl)
    }

    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        pool.shutdownNow()
        web.destroy()
        super.onDestroy()
    }

    inner class NativeBridge(private val ctx: Context) {
        @JavascriptInterface
        fun localNetworkCidr(): String {
            return try {
                val wm = ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
                val dhcp = wm.dhcpInfo
                if (dhcp.ipAddress == 0 || dhcp.netmask == 0) return ""
                val ip = intToIp(dhcp.ipAddress)
                val mask = dhcp.netmask
                val prefix = Integer.bitCount(mask)
                val network = dhcp.ipAddress and mask
                "${intToIp(network)}/$prefix"
            } catch (_: Exception) { "" }
        }

        @JavascriptInterface
        fun startDiscovery(cidr: String) {
            val parts = cidr.split("/")
            if (parts.size != 2) { deliver(JSONObject().put("error", "تعذر قراءة نطاق الشبكة")); return }
            val prefix = parts[1].toIntOrNull() ?: 0
            val base = ipToLong(parts[0]) ?: run { deliver(JSONObject().put("error", "عنوان الشبكة غير صالح")); return }
            if (prefix !in 16..30) { deliver(JSONObject().put("error", "نطاق الشبكة غير مدعوم للفحص الآمن")); return }
            val hostBits = 32 - prefix
            val count = (1 shl hostBits) - 2
            if (count !in 1..1022) { deliver(JSONObject().put("error", "النطاق كبير جداً للفحص من الهاتف")); return }
            Thread {
                try {
                    val found = JSONArray()
                    val futures = (1 until count + 1).map { offset ->
                        pool.submit<JSONObject?> {
                            val address = longToIp(base + offset)
                            try {
                                val inet = InetAddress.getByName(address)
                                val ports = JSONArray()
                                val evidence = JSONArray()
                                var reachable = inet.isReachable(250)
                                if (reachable) evidence.put("ICMP")
                                val commonPorts = intArrayOf(80, 443, 22, 53, 554, 9100, 8291, 8728, 8729, 8080)
                                for (port in commonPorts) {
                                    try {
                                        java.net.Socket().use { socket ->
                                            socket.connect(java.net.InetSocketAddress(address, port), 120)
                                            ports.put(port)
                                            reachable = true
                                        }
                                    } catch (_: Exception) { }
                                }
                                if (reachable) {
                                    val gateway = address == gatewayIp()
                                    val camera = (0 until ports.length()).any { ports.optInt(it) == 554 }
                                    val printer = (0 until ports.length()).any { ports.optInt(it) == 9100 }
                                    val router = (0 until ports.length()).any { ports.optInt(it) in intArrayOf(8291, 8728, 8729) }
                                    val kind = when { gateway || router -> "راوتر / بوابة"; camera -> "كاميرا / NVR محتمل"; printer -> "طابعة محتملة"; else -> "جهاز شبكة" }
                                    JSONObject().put("ip", address)
                                        .put("hostname", address)
                                        .put("mac", readMac(address))
                                        .put("vendor", "غير معروف")
                                        .put("type", kind)
                                        .put("reachable", true)
                                        .put("open_ports", ports)
                                        .put("confidence", if (gateway || router || camera || printer) 0.75 else 0.45)
                                        .put("evidence", evidence.put("TCP ports"))
                                } else null
                            } catch (_: Exception) { null }
                        }
                    }
                    futures.forEach { future -> try { future.get(15, TimeUnit.SECONDS)?.let { found.put(it) } } catch (_: Exception) {} }
                    deliver(JSONObject().put("scan_complete", true).put("cidr", cidr)
                        .put("scanned", count).put("devices", found)
                        .put("note", "اكتشاف أولي للأجهزة التي تستجيب للفحص؛ قد لا تظهر الأجهزة التي تحجب ICMP."))
                } catch (e: Exception) {
                    deliver(JSONObject().put("error", e.message ?: "فشل الفحص"))
                }
            }.start()
        }

        private fun deliver(result: JSONObject) {
            runOnUiThread {
                web.evaluateJavascript("window.onNativeDiscoveryResult && window.onNativeDiscoveryResult(" +
                    JSONObject.quote(result.toString()) + ")", null)
            }
        }

        private fun gatewayIp(): String = try {
            val wm = ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
            intToIp(wm.dhcpInfo.gateway)
        } catch (_: Exception) { "" }

        private fun readMac(ip: String): String {
            return try {
                val lines = java.io.File("/proc/net/arp").readLines()
                val line = lines.drop(1).firstOrNull { it.trim().startsWith("$ip ") }
                line?.trim()?.split(Regex("\\s+"))?.getOrNull(3) ?: ""
            } catch (_: Exception) { "" }
        }
    }

    private fun intToIp(value: Int): String =
        (0..3).joinToString(".") { ((value shr (it * 8)) and 0xff).toString() }

    private fun ipToLong(ip: String): Long? = try {
        val bytes = InetAddress.getByName(ip).address
        bytes.fold(0L) { acc, b -> (acc shl 8) or (b.toLong() and 0xff) }
    } catch (_: Exception) { null }

    private fun longToIp(value: Long): String =
        (24 downTo 0 step 8).joinToString(".") { ((value shr it) and 0xff).toString() }
}

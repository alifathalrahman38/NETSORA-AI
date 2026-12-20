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
import java.util.concurrent.atomic.AtomicInteger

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
                                    val mac = readMac(address)
                                    JSONObject().put("ip", address)
                                        .put("hostname", address)
                                        .put("mac", mac)
                                        .put("vendor", vendorFromMac(mac))
                                        .put("vendor_confidence", if (mac.isNotBlank()) "OUI hint" else "غير متاح")
                                        .put("type", kind)
                                        .put("reachable", true)
                                        .put("open_ports", ports)
                                        .put("confidence", if (gateway || router || camera || printer) 0.75 else 0.45)
                                        .put("evidence", evidence.put("TCP ports"))
                                } else null
                            } catch (_: Exception) { null }
                        }
                    }
                    val completed = AtomicInteger(0)
                    futures.forEach { future ->
                        try { future.get(15, TimeUnit.SECONDS)?.let { found.put(it) } } catch (_: Exception) { }
                        val done = completed.incrementAndGet()
                        deliverProgress(done, count, cidr)
                    }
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

        private fun deliverProgress(done: Int, total: Int, cidr: String) {
            runOnUiThread {
                web.evaluateJavascript("window.onNativeDiscoveryProgress && window.onNativeDiscoveryProgress(" +
                    "$done, $total, " + JSONObject.quote(cidr) + ")", null)
            }
        }

        private fun gatewayIp(): String = try {
            val wm = ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
            intToIp(wm.dhcpInfo.gateway)
        } catch (_: Exception) { "" }

        // OUI is a manufacturer hint, never an exact model identification.
        private fun vendorFromMac(mac: String): String {
            if (mac.isBlank()) return "غير متاح من الهاتف"
            val oui = mac.uppercase().replace('-', ':').take(8)
            return when (oui) {
                "00:0C:42", "2C:C8:1B", "4C:5E:0C" -> "MikroTik"
                "18:E8:29", "24:5A:4C", "FC:EC:DA", "68:D7:9A" -> "Ubiquiti"
                "F4:F2:6D", "50:C7:BF", "C0:06:C3" -> "TP-Link"
                "00:1B:11", "48:46:FB", "AC:CF:85" -> "Huawei"
                "00:1E:49", "3C:2C:30" -> "Dell"
                "00:1A:A0", "3C:D9:2B" -> "HP"
                "00:11:32" -> "Synology"
                "00:18:AE", "44:19:B6", "BC:AD:28", "80:7D:3A" -> "Hikvision"
                "A4:14:37", "3C:EF:8C", "00:12:16", "E0:50:8B" -> "Dahua"
                "00:1B:09", "00:25:84" -> "Cisco"
                "00:1E:58", "1C:7E:E5" -> "D-Link"
                "00:1B:2F", "20:E5:2A" -> "Netgear"
                "00:26:CB" -> "Apple"
                "00:0A:F5", "3C:52:82" -> "Intel"
                else -> "شركة غير محددة (OUI)"
            }
        }
        private fun readMac(ip: String): String {
            return try {
                val lines = java.io.File("/proc/net/arp").readLines()
                val line = lines.drop(1).firstOrNull { it.trim().startsWith("$ip ") }
                val mac = line?.trim()?.split(Regex("\\s+"))?.getOrNull(3) ?: ""
                if (mac.matches(Regex("(?i)([0-9a-f]{2}:){5}[0-9a-f]{2}")) &&
                    mac.lowercase() != "00:00:00:00:00:00") mac.uppercase() else ""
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

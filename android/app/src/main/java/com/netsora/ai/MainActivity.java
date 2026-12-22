package com.netsora.ai;

import android.app.Activity;
import android.os.Bundle;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.webkit.WebViewAssetLoader;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebResourceRequest;
import android.content.Intent;
import android.net.Uri;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.LinkProperties;
import android.net.LinkAddress;
import android.net.wifi.WifiManager;
import android.view.ViewGroup;
import org.json.JSONArray;
import org.json.JSONObject;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.InterfaceAddress;
import java.net.Inet4Address;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Map;
import java.io.BufferedReader;
import java.io.FileReader;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class MainActivity extends Activity {
    private WebView webView;
    private final java.util.concurrent.atomic.AtomicBoolean scanRunning = new java.util.concurrent.atomic.AtomicBoolean(false);
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private static final String HOME = "https://appassets.androidplatform.net/assets/netsora/index.html";
    private WebViewAssetLoader assetLoader;
    private static final int[] PORTS = {21, 22, 23, 53, 80, 443, 445, 554, 515, 631, 1883, 3389, 4370, 5000, 5001, 5900, 8000, 8080, 8443, 9100, 10000, 8291, 8728, 8729, 37777, 34567};

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        webView = new WebView(this);
        webView.setLayoutParams(new ViewGroup.LayoutParams(-1, -1));
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setLoadsImagesAutomatically(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setGeolocationEnabled(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        webView.setHorizontalScrollBarEnabled(false);
        webView.setVerticalScrollBarEnabled(false);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            settings.setSafeBrowsingEnabled(true);
        }
        assetLoader = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();
        webView.addJavascriptInterface(new NativeBridge(), "NetsoraNative");
        webView.setWebViewClient(new WebViewClient() {
            @Override public android.webkit.WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return assetLoader.shouldInterceptRequest(request.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if ("https".equals(uri.getScheme())
                        && "appassets.androidplatform.net".equals(uri.getHost())) return false;
                // Only ordinary web links may leave the app; never launch javascript:, file: or content:.
                if ("https".equals(uri.getScheme()) || "http".equals(uri.getScheme())) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
                    catch (android.content.ActivityNotFoundException ignored) {}
                }
                return true;
            }
        });
        webView.setWebChromeClient(new WebChromeClient());
        setContentView(webView);
        if (state == null) webView.loadUrl(HOME); else webView.restoreState(state);
    }

    private class NativeBridge {
        @JavascriptInterface public String version() { return "2.5.10-android-native"; }

        @JavascriptInterface public String localNetworkCidr() {
            // Inspect every Android Wi-Fi network, not only the default route.
            try {
                ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
                if (cm != null) {
                    Network active = cm.getActiveNetwork();
                    if (active != null) {
                        NetworkCapabilities caps = cm.getNetworkCapabilities(active);
                        if (caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
                            String cidr = cidrFromLinkProperties(cm.getLinkProperties(active));
                            if (!cidr.isEmpty()) return cidr;
                        }
                    }
                    for (Network network : cm.getAllNetworks()) {
                        NetworkCapabilities caps = cm.getNetworkCapabilities(network);
                        if (caps == null || !caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) continue;
                        String cidr = cidrFromLinkProperties(cm.getLinkProperties(network));
                        if (!cidr.isEmpty()) return cidr;
                    }
                }
            } catch (Exception ignored) {}
            // OEM Android builds use many interface names, not only wlan* or wifi*.
            try {
                Enumeration<NetworkInterface> interfaces = NetworkInterface.getNetworkInterfaces();
                if (interfaces != null) {
                    String fallback = "";
                    while (interfaces.hasMoreElements()) {
                        NetworkInterface ni = interfaces.nextElement();
                        if (!ni.isUp() || ni.isLoopback()) continue;
                        String ifName = ni.getName() == null ? "" : ni.getName().toLowerCase();
                        boolean wifi = ifName.contains("wlan") || ifName.startsWith("wifi")
                                || ifName.contains("swlan") || ifName.contains("p2p");
                        for (InterfaceAddress ia : ni.getInterfaceAddresses()) {
                            if (!(ia.getAddress() instanceof Inet4Address)) continue;
                            String cidr = boundedPrivateCidr(ia.getAddress().getHostAddress(),
                                    ia.getNetworkPrefixLength());
                            if (cidr.isEmpty()) continue;
                            if (wifi) return cidr;
                            if (fallback.isEmpty()) fallback = cidr;
                        }
                    }
                    if (!fallback.isEmpty()) return fallback;
                }
            } catch (Exception ignored) {}
            // Last-resort fallback for Android/OEM builds where LinkProperties
            // does not expose the Wi-Fi interface address to the app.
            try {
                WifiManager wifi = (WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
                if (wifi != null) {
                    android.net.DhcpInfo dhcp = wifi.getDhcpInfo();
                    if (dhcp != null && dhcp.ipAddress != 0 && dhcp.netmask != 0) {
                        String ip = littleEndianIp(dhcp.ipAddress);
                        int prefix = prefixFromLittleEndianMask(dhcp.netmask);
                        String cidr = boundedPrivateCidr(ip, prefix);
                        if (!cidr.isEmpty()) return cidr;
                    }
                }
            } catch (Exception ignored) {}
            return "";
        }

        private String littleEndianIp(int value) {
            return (value & 255) + "." + ((value >> 8) & 255) + "."
                    + ((value >> 16) & 255) + "." + ((value >> 24) & 255);
        }

        private int prefixFromLittleEndianMask(int mask) {
            long m = ((long)(mask & 255) << 24) | ((long)((mask >> 8) & 255) << 16)
                    | ((long)((mask >> 16) & 255) << 8) | ((long)((mask >> 24) & 255));
            int prefix = Long.bitCount(m);
            long expected = prefix == 0 ? 0 : (0xffffffffL << (32 - prefix)) & 0xffffffffL;
            return m == expected ? prefix : -1;
        }

        private String cidrFromLinkProperties(LinkProperties links) {
            if (links == null) return "";
            for (LinkAddress link : links.getLinkAddresses()) {
                if (!(link.getAddress() instanceof Inet4Address)) continue;
                String cidr = boundedPrivateCidr(link.getAddress().getHostAddress(),
                        link.getPrefixLength());
                if (!cidr.isEmpty()) return cidr;
            }
            return "";
        }

        // Identify the default IPv4 gateway from Android's active Wi-Fi route.
        // This is a routing fact, not a vendor/model guess.
        private String detectGatewayIp() {
            try {
                ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
                if (cm != null) {
                    Network active = cm.getActiveNetwork();
                    if (active != null) {
                        String gateway = gatewayFromLinkProperties(cm.getLinkProperties(active));
                        if (!gateway.isEmpty()) return gateway;
                    }
                    for (Network network : cm.getAllNetworks()) {
                        NetworkCapabilities caps = cm.getNetworkCapabilities(network);
                        if (caps == null || !caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) continue;
                        String gateway = gatewayFromLinkProperties(cm.getLinkProperties(network));
                        if (!gateway.isEmpty()) return gateway;
                    }
                }
            } catch (Exception ignored) {}
            // Compatibility fallback for OEM builds exposing DHCP information.
            try {
                WifiManager wifi = (WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
                if (wifi != null) {
                    android.net.DhcpInfo dhcp = wifi.getDhcpInfo();
                    if (dhcp != null && dhcp.gateway != 0) return littleEndianIp(dhcp.gateway);
                }
            } catch (Exception ignored) {}
            return "";
        }

        private String gatewayFromLinkProperties(LinkProperties links) {
            if (links == null) return "";
            for (android.net.RouteInfo route : links.getRoutes()) {
                if (!route.isDefaultRoute()) continue;
                InetAddress gateway = route.getGateway();
                if (gateway instanceof Inet4Address) return gateway.getHostAddress();
            }
            return "";
        }

        @JavascriptInterface public void startDiscovery(final String cidr) {
            try { validateCidr(cidr); }
            catch (Exception e) {
                deliverError(e.getMessage());
                return;
            }
            // Prevent repeated taps from launching overlapping full-subnet scans.
            if (!scanRunning.compareAndSet(false, true)) {
                deliverError("يوجد فحص جارٍ بالفعل. انتظر حتى تظهر نتيجته قبل بدء فحص جديد.");
                return;
            }
            new Thread(() -> {
                try {
                    scanCidr(cidr);
                } finally {
                    scanRunning.set(false);
                }
            }, "netsora-scan").start();
        }
    }

    private static String boundedPrivateCidr(String ip, int prefix) {
        // Keep automatic scans bounded to at most 2046 usable hosts.
        if (prefix < 21 || prefix > 30) return "";
        try {
            long address = ipToLong(ip);
            long mask = (0xffffffffL << (32 - prefix)) & 0xffffffffL;
            long network = address & mask;
            int a = (int)((network >> 24) & 255), b = (int)((network >> 16) & 255);
            boolean privateRange = a == 10 || (a == 172 && b >= 16 && b <= 31) || (a == 192 && b == 168);
            return privateRange ? longToIp(network) + "/" + prefix : "";
        } catch (Exception ignored) { return ""; }
    }

    private static long ipToLong(String ip) throws Exception {
        String[] p = ip.split("\\.");
        if (p.length != 4) throw new Exception("عنوان IPv4 غير صحيح.");
        long value = 0;
        for (String part : p) {
            int n;
            try { n = Integer.parseInt(part); } catch (Exception e) { throw new Exception("عنوان IPv4 غير صحيح."); }
            if (n < 0 || n > 255) throw new Exception("عنوان IPv4 غير صحيح.");
            value = (value << 8) | n;
        }
        return value;
    }

    private static String longToIp(long value) {
        return ((value >> 24) & 255) + "." + ((value >> 16) & 255) + "." + ((value >> 8) & 255) + "." + (value & 255);
    }

    private long[] validateCidr(String cidr) throws Exception {
        if (cidr == null || !cidr.matches("\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}/(?:2[1-9]|30)"))
            throw new Exception("نطاق الشبكة غير مدعوم. يجب أن يكون /21 إلى /30 حتى لا يتجاوز الفحص 2046 عنواناً.");
        String[] parts = cidr.split("/");
        long address = ipToLong(parts[0]);
        int prefix = Integer.parseInt(parts[1]);
        long mask = (0xffffffffL << (32 - prefix)) & 0xffffffffL;
        long network = address & mask;
        long broadcast = network | (~mask & 0xffffffffL);
        if (address != network) throw new Exception("اكتب عنوان الشبكة الأساسي، مثال: 10.29.0.0/21.");
        int a = (int)((network >> 24) & 255), b = (int)((network >> 16) & 255);
        boolean privateRange = a == 10 || (a == 172 && b >= 16 && b <= 31) || (a == 192 && b == 168);
        if (!privateRange) throw new Exception("الفحص مسموح فقط داخل نطاق IPv4 خاص.");
        return new long[]{network + 1, broadcast - 1, network, prefix};
    }

    private void scanCidr(String cidr) {
        final long scanStartedAt = android.os.SystemClock.elapsedRealtime();
        final long[] range;
        try { range = validateCidr(cidr); }
        catch (Exception e) { deliverError(e.getMessage()); return; }
        final JSONArray devices = new JSONArray();
        final String gatewayIp = new NativeBridge().detectGatewayIp();
        final Map<String, String> arp = readArpTable();
        final AtomicInteger completed = new AtomicInteger(0);
        int total = (int)(range[1] - range[0] + 1);
        final CountDownLatch latch = new CountDownLatch(total);
        ExecutorService pool = Executors.newFixedThreadPool(48);
        for (long host = range[0]; host <= range[1]; host++) {
            final String ip = longToIp(host);
            pool.execute(() -> {
                try {
                    JSONArray open = new JSONArray();
                    boolean alive = false;
                    try { alive = InetAddress.getByName(ip).isReachable(250); } catch (Exception ignored) {}
                    for (int port : PORTS) {
                        try (Socket socket = new Socket()) {
                            socket.connect(new InetSocketAddress(ip, port), 120);
                            open.put(port); alive = true;
                        } catch (Exception ignored) {}
                    }
                    if (alive) {
                        try {
                            JSONObject d = new JSONObject();
                            String hostname = reverseName(ip);
                            boolean isDefaultGateway = ip.equals(gatewayIp);
                            String type = classify(open, hostname, isDefaultGateway);
                            d.put("ip", ip);
                            d.put("hostname", hostname);
                            d.put("name", hostname.isEmpty() ? friendlyDeviceName(type, ip) : hostname);
                            d.put("mac", arp.containsKey(ip) ? arp.get(ip) : "");
                            d.put("mac_status", arp.containsKey(ip) ? "مستخرج من جدول الجيران" : "Android حجب قراءة MAC؛ يلزم Agent أو ARP من الراوتر");
                            d.put("vendor", arp.containsKey(ip) ? vendorFromMac(arp.get(ip)) : "غير متاح دون MAC");
                            d.put("manufacturer", arp.containsKey(ip) ? vendorFromMac(arp.get(ip)) : "");
                            d.put("manufacturer_status", arp.containsKey(ip) ? "تقدير من بادئة MAC (OUI)، وليس إثباتاً للطراز" : "لم يتوفر MAC لتحديد الشركة");
                            d.put("model", "");
                            d.put("model_status", "لم يتم جلب رقم الطراز من واجهة الجهاز أو SNMP بعد");
                            d.put("os", "");
                            d.put("os_status", "لم يتم التعرف على نظام التشغيل");
                            JSONArray sources = new JSONArray();
                            sources.put("فحص IPv4 محلي");
                            if (arp.containsKey(ip)) sources.put("جدول ARP/الجيران");
                            if (hostname != null && !hostname.isEmpty()) sources.put("DNS عكسي");
                            if (open.length() > 0) sources.put("منافذ TCP المستجيبة");
                            d.put("discovery_sources", sources);
                            d.put("type", type);
                            d.put("is_default_gateway", isDefaultGateway);
                            d.put("confidence", isDefaultGateway ? 0.92 : (open.length() > 0 ? 0.55 : 0.2));
                            d.put("open_ports", open);
                            JSONArray evidence = new JSONArray();
                            if (isDefaultGateway) evidence.put("عنوان البوابة الافتراضية الذي أعلنه Android للشبكة الحالية");
                            if (open.length() > 0) evidence.put("استجابة TCP للمنافذ المرصودة");
                            else evidence.put("استجابة ICMP محتملة؛ يلزم التحقق");
                            d.put("evidence", evidence);
                            synchronized (devices) { devices.put(d); }
                        } catch (org.json.JSONException ignored) {}
                    }
                } finally { int done = completed.incrementAndGet(); if (done % 25 == 0 || done == total) deliverProgress(done, total, cidr); latch.countDown(); }
            });
        }
        boolean scanFinished = false;
        try { scanFinished = latch.await(180, TimeUnit.SECONDS); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        pool.shutdownNow();
        // Refresh ARP after probes: successful TCP connections may have populated the kernel cache.
        final Map<String, String> refreshedArp = readArpTable();
        synchronized (devices) {
            java.util.HashSet<String> recordedIps = new java.util.HashSet<>();
            for (int i = 0; i < devices.length(); i++) {
                JSONObject device = devices.optJSONObject(i);
                if (device == null) continue;
                String ip = device.optString("ip", "");
                recordedIps.add(ip);
                String mac = refreshedArp.get(ip);
                if (mac != null && !mac.isEmpty()) {
                    try {
                        device.put("mac", mac);
                        device.put("mac_status", "مستخرج بعد الفحص من جدول الجيران");
                        String vendor = vendorFromMac(mac);
                        device.put("vendor", vendor);
                        if (!"غير معروف من MAC".equals(vendor)) {
                            JSONArray evidence = device.optJSONArray("evidence");
                            if (evidence == null) evidence = new JSONArray();
                            evidence.put("مطابقة بادئة MAC (OUI): " + vendor);
                            device.put("evidence", evidence);
                        }
                    } catch (org.json.JSONException ignored) {}
                }
            }
            // Some devices block ICMP and all probed TCP ports but still appear in
            // Android's neighbour cache. Include those ARP-only observations too.
            for (Map.Entry<String, String> entry : refreshedArp.entrySet()) {
                String ip = entry.getKey();
                if (recordedIps.contains(ip)) continue;
                try {
                    long address = ipToLong(ip);
                    if (address < range[0] || address > range[1]) continue;
                    String mac = entry.getValue();
                    String vendor = vendorFromMac(mac);
                    JSONObject device = new JSONObject();
                    String type = "جهاز شبكة — تم التعرف عليه من ARP فقط";
                    device.put("ip", ip);
                    device.put("hostname", reverseName(ip));
                    device.put("name", friendlyDeviceName(type, ip));
                    device.put("mac", mac);
                    device.put("mac_status", "مستخرج من جدول الجيران بعد الفحص");
                    device.put("vendor", vendor);
                    device.put("manufacturer", vendor);
                    device.put("manufacturer_status", "تقدير من بادئة MAC (OUI)، وليس إثباتاً للطراز");
                    device.put("model", "");
                    device.put("model_status", "لم يتم جلب رقم الطراز من واجهة الجهاز أو SNMP بعد");
                    device.put("os", "");
                    device.put("os_status", "لم يتم التعرف على نظام التشغيل");
                    JSONArray sources = new JSONArray();
                    sources.put("جدول ARP/الجيران");
                    device.put("discovery_sources", sources);
                    device.put("type", type);
                    device.put("confidence", 0.45);
                    device.put("open_ports", new JSONArray());
                    JSONArray evidence = new JSONArray();
                    evidence.put("عنوان MAC موجود في جدول ARP/الجيران");
                    if (!"غير معروف من MAC".equals(vendor)) evidence.put("مطابقة بادئة MAC (OUI): " + vendor);
                    device.put("evidence", evidence);
                    devices.put(device);
                    recordedIps.add(ip);
                } catch (Exception ignored) {}
            }
        }
        JSONObject result = new JSONObject();
        try {
            result.put("devices", devices);
            result.put("scanned", completed.get());
            result.put("scan_total", total);
            result.put("scan_duration_ms", android.os.SystemClock.elapsedRealtime() - scanStartedAt);
            result.put("scan_complete", scanFinished && completed.get() == total);
            result.put("cidr", longToIp(range[2]) + "/" + range[3]);
            result.put("gateway_ip", gatewayIp);
            result.put("gateway_detection", gatewayIp.isEmpty() ? "غير متاح من Android" : "Android default route");
            result.put("engine", "Android native bounded IPv4 discovery");
            result.put("note", scanFinished && completed.get() == total
                    ? "اكتمل فحص جميع العناوين. قد لا يظهر MAC على بعض إصدارات Android بسبب قيود النظام؛ يلزم SNMP أو API للتعرف الدقيق على الموديل."
                    : "انتهت مهلة الفحص قبل إكمال جميع العناوين. النتائج جزئية؛ أعد الفحص أو استخدم نطاقاً أصغر.");
        } catch (Exception ignored) {}
        final String payload = result.toString();
        mainHandler.post(() -> { if (webView != null) webView.evaluateJavascript("window.onNativeDiscoveryResult(" + JSONObject.quote(payload) + ")", null); });
    }

    private Map<String, String> readArpTable() {
        Map<String, String> entries = new HashMap<>();
        // First try the legacy kernel ARP table. Access can be restricted on newer Android builds.
        try (BufferedReader reader = new BufferedReader(new FileReader("/proc/net/arp"))) {
            String line;
            reader.readLine();
            while ((line = reader.readLine()) != null) {
                String[] fields = line.trim().split("\\s+");
                if (fields.length >= 4 && fields[3].matches("(?i)([0-9a-f]{2}:){5}[0-9a-f]{2}")
                        && !fields[3].equalsIgnoreCase("00:00:00:00:00:00")) {
                    entries.put(fields[0], fields[3].toUpperCase());
                }
            }
        } catch (Exception ignored) {}
        // Fallback to the Android/Linux neighbour table. This may also be restricted by the OS.
        try {
            Process process = new ProcessBuilder("ip", "neigh", "show").redirectErrorStream(true).start();
            try (BufferedReader reader = new BufferedReader(new java.io.InputStreamReader(process.getInputStream()))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    String[] fields = line.trim().split("\\s+");
                    if (fields.length < 4) continue;
                    String ip = fields[0];
                    for (int i = 1; i + 1 < fields.length; i++) {
                        if ("lladdr".equalsIgnoreCase(fields[i])
                                && fields[i + 1].matches("(?i)([0-9a-f]{2}:){5}[0-9a-f]{2}")
                                && !fields[i + 1].equalsIgnoreCase("00:00:00:00:00:00")) {
                            entries.put(ip, fields[i + 1].toUpperCase());
                            break;
                        }
                    }
                }
            }
            process.waitFor(2, TimeUnit.SECONDS);
            process.destroy();
        } catch (Exception ignored) {}
        return entries;
    }

    // Conservative OUI hints: these identify a registered MAC prefix, not the exact device model.
    private String vendorFromMac(String mac) {
        if (mac == null || mac.length() < 8) return "غير معروف من MAC";
        String normalized = mac.toUpperCase().replace('-', ':');
        try {
            int firstOctet = Integer.parseInt(normalized.substring(0, 2), 16);
            // Locally administered addresses are commonly randomized by phones;
            // their prefix is not a reliable manufacturer identifier.
            if ((firstOctet & 0x02) != 0) return "MAC خاص/عشوائي — لا يمكن تحديد الشركة";
        } catch (Exception ignored) { return "غير معروف من MAC"; }
        String prefix = normalized.substring(0, 8);
        switch (prefix) {
            case "00:0C:42": case "2C:C8:1B": case "4C:5E:0C":
                return "MikroTik";
            case "18:E8:29": case "24:5A:4C": case "FC:EC:DA":
                return "Ubiquiti";
            case "F4:F2:6D": case "50:C7:BF": case "C0:06:C3":
                return "TP-Link";
            case "00:1B:11": case "48:46:FB": case "AC:CF:85":
                return "Huawei";
            case "00:18:AE": case "C0:56:E3":
                return "Hikvision";
            case "A4:14:37": case "3C:EF:8C":
                return "Dahua";
            case "00:1A:A0": case "3C:D9:2B":
                return "HP";
            case "00:1E:49": case "3C:2C:30":
                return "Dell";
            case "00:11:32":
                return "Synology";
            case "00:90:A9": case "00:40:8C":
                return "Axis";
            case "00:50:56":
                return "VMware";
            case "00:15:5D":
                return "Microsoft Hyper-V";
            case "DC:A6:32":
                return "Raspberry Pi";
            default:
                return "غير معروف من MAC";
        }
    }

    private String reverseName(String ip) {
        try {
            String name = InetAddress.getByName(ip).getCanonicalHostName();
            return name.equals(ip) ? "" : name;
        } catch (Exception e) { return ""; }
    }

    private String classify(JSONArray ports, String hostname, boolean isDefaultGateway) {
        String name = hostname == null ? "" : hostname.toLowerCase(java.util.Locale.ROOT);
        if (isDefaultGateway) return "بوابة الشبكة / راوتر محتمل";
        // Hostname clues are hints only; port evidence takes precedence.
        if (has(ports, 4370) || containsAny(name, "zkteco", "zk-", "anviz", "suprema", "biometric", "attendance", "finger"))
            return "جهاز حضور وانصراف / بصمة محتمل";
        if (has(ports, 554) || has(ports, 37777) || has(ports, 8000) || has(ports, 34567)
                || containsAny(name, "nvr", "dvr", "camera", "ipc", "hikvision", "dahua"))
            return "كاميرا / NVR محتمل";
        if (has(ports, 8291) || has(ports, 8728) || has(ports, 8729) || containsAny(name, "mikrotik", "routeros"))
            return "MikroTik محتمل";
        if (has(ports, 9100) || has(ports, 631) || has(ports, 515) || containsAny(name, "printer", "print", "hp-"))
            return "طابعة محتملة";
        if (has(ports, 3389) || has(ports, 445) || has(ports, 139)) return "Windows / كمبيوتر محتمل";
        if (containsAny(name, "unifi", "ubnt", "access-point", "ap-"))
            return "نقطة وصول Wi-Fi محتملة";
        if (has(ports, 5000) || has(ports, 5001)) return "NAS / جهاز تخزين محتمل";
        if (has(ports, 5900)) return "كمبيوتر / إدارة عن بُعد محتمل";
        if (has(ports, 1883) || has(ports, 8883)) return "جهاز إنترنت أشياء IoT محتمل";
        if (has(ports, 22) && (has(ports, 80) || has(ports, 443))) return "خادم / راوتر محتمل";
        if (has(ports, 80) || has(ports, 443) || has(ports, 8080) || has(ports, 8443))
            return "جهاز بواجهة ويب — النوع غير مؤكد";
        return "جهاز شبكة — النوع غير مؤكد";
    }

    private String friendlyDeviceName(String type, String ip) {
        if (type == null || type.isEmpty()) return "جهاز شبكة " + ip;
        if (type.contains("محتمل")) return type.replace(" محتمل", "") + " · " + ip;
        if (type.contains("غير مؤكد")) return "جهاز غير محدد · " + ip;
        return type + " · " + ip;
    }
    private boolean containsAny(String value, String... hints) {
        for (String hint : hints) if (value.contains(hint)) return true;
        return false;
    }
    private boolean has(JSONArray a, int v) { for(int i=0;i<a.length();i++) if(a.optInt(i)==v) return true; return false; }

    private void deliverProgress(int completed, int total, String cidr) {
        final int done = completed;
        final int count = total;
        final String range = cidr;
        mainHandler.post(() -> { if (webView != null) webView.evaluateJavascript(
                "if(window.onNativeDiscoveryProgress)window.onNativeDiscoveryProgress(" + done + "," + count + "," + JSONObject.quote(range) + ")", null); });
    }

    private void deliverError(String message) {
        JSONObject o = new JSONObject();
        try { o.put("error", message); } catch(Exception ignored) {}
        final String payload = o.toString();
        mainHandler.post(() -> webView.evaluateJavascript("window.onNativeDiscoveryResult(" + JSONObject.quote(payload) + ")", null));
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        if (webView != null) webView.saveState(out);
        super.onSaveInstanceState(out);
    }

    @Override protected void onPause() {
        if (webView != null) webView.onPause();
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        if (webView != null) webView.onResume();
    }

    @Override protected void onDestroy() {
        if (webView != null) {
            webView.stopLoading();
            webView.removeJavascriptInterface("NetsoraNative");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack(); else super.onBackPressed();
    }
}
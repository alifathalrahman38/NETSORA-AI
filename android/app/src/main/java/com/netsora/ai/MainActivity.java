package com.netsora.ai;

import android.app.Activity;
import android.os.Bundle;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import android.content.SharedPreferences;
import android.util.Base64;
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
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.Socket;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.HttpsURLConnection;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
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

        private class RouterProposal {
            String id, host, username, action, interfaceId, interfaceName;
            String beforeValue, afterValue;
            long expiresAt;
        }
        private final Map<String, RouterProposal> routerProposals = new HashMap<>();

        private boolean safeManagementText(String value, int max) {
            if (value == null) return false;
            String clean = value.trim();
            if (clean.isEmpty() || clean.length() > max) return false;
            for (int i = 0; i < clean.length(); i++) {
                char ch = clean.charAt(i);
                if (Character.isISOControl(ch)) return false;
            }
            return true;
        }

        private byte[] routerLength(int n) throws IOException {
            if (n < 0) throw new IOException("Invalid RouterOS API word length.");
            if (n < 0x80) return new byte[]{(byte)n};
            if (n < 0x4000) return new byte[]{(byte)((n >> 8) | 0x80), (byte)n};
            if (n < 0x200000) return new byte[]{(byte)((n >> 16) | 0xC0), (byte)(n >> 8), (byte)n};
            if (n < 0x10000000) return new byte[]{(byte)((n >> 24) | 0xE0), (byte)(n >> 16), (byte)(n >> 8), (byte)n};
            return new byte[]{(byte)0xF0, (byte)(n >> 24), (byte)(n >> 16), (byte)(n >> 8), (byte)n};
        }

        private void writeRouterSentence(SSLSocket socket, List<String> words) throws Exception {
            OutputStream out = socket.getOutputStream();
            for (String word : words) {
                byte[] raw = word.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                out.write(routerLength(raw.length));
                out.write(raw);
            }
            out.write(0);
            out.flush();
        }

        private int readRouterLength(InputStream in) throws Exception {
            int first = in.read();
            if (first < 0) throw new IOException("Router closed the API-SSL connection.");
            if (first < 0x80) return first;
            if (first < 0xC0) return ((first & 0x3F) << 8) | readRouterExact(in, 1)[0] & 0xFF;
            if (first < 0xE0) {
                byte[] rest = readRouterExact(in, 2);
                return ((first & 0x1F) << 16) | ((rest[0] & 0xFF) << 8) | (rest[1] & 0xFF);
            }
            if (first < 0xF0) {
                byte[] rest = readRouterExact(in, 3);
                return ((first & 0x0F) << 24) | ((rest[0] & 0xFF) << 16)
                        | ((rest[1] & 0xFF) << 8) | (rest[2] & 0xFF);
            }
            byte[] rest = readRouterExact(in, 4);
            return ((rest[0] & 0xFF) << 24) | ((rest[1] & 0xFF) << 16)
                    | ((rest[2] & 0xFF) << 8) | (rest[3] & 0xFF);
        }

        private byte[] readRouterExact(InputStream in, int count) throws Exception {
            byte[] data = new byte[count];
            int offset = 0;
            while (offset < count) {
                int n = in.read(data, offset, count - offset);
                if (n < 0) throw new IOException("Incomplete RouterOS API response.");
                offset += n;
            }
            return data;
        }

        private List<String> readRouterSentence(SSLSocket socket) throws Exception {
            List<String> words = new ArrayList<>();
            InputStream in = socket.getInputStream();
            while (true) {
                int size = readRouterLength(in);
                if (size == 0) return words;
                if (size > 1024 * 1024) throw new IOException("RouterOS API word exceeds the size limit.");
                words.add(new String(readRouterExact(in, size), java.nio.charset.StandardCharsets.UTF_8));
            }
        }

        private List<Map<String, String>> readRouterReply(SSLSocket socket) throws Exception {
            List<Map<String, String>> rows = new ArrayList<>();
            while (true) {
                List<String> words = readRouterSentence(socket);
                if (words.isEmpty()) continue;
                String type = words.get(0);
                if ("!re".equals(type)) {
                    Map<String, String> row = new HashMap<>();
                    for (int i = 1; i < words.size(); i++) {
                        String word = words.get(i);
                        if (word.startsWith("=")) {
                            int split = word.indexOf('=', 1);
                            if (split > 1) row.put(word.substring(1, split), word.substring(split + 1));
                        }
                    }
                    rows.add(row);
                } else if ("!trap".equals(type) || "!fatal".equals(type)) {
                    throw new IOException("RouterOS rejected the requested API operation.");
                } else if ("!done".equals(type)) {
                    return rows;
                }
            }
        }

        private SSLSocket connectRouterApiSsl(String host, String username, String password) throws Exception {
            if (!isPrivateIPv4(host)) throw new IllegalArgumentException("أدخل عنوان IPv4 خاصاً للراوتر.");
            if (username == null || username.trim().isEmpty() || password == null || password.isEmpty())
                throw new IllegalArgumentException("اسم المستخدم وكلمة المرور مطلوبان.");
            SSLSocket socket = (SSLSocket)((SSLSocketFactory)SSLSocketFactory.getDefault()).createSocket();
            boolean ready = false;
            try {
                socket.connect(new InetSocketAddress(host, 8729), 7000);
                socket.setSoTimeout(7000);
                socket.startHandshake();
                if (!HttpsURLConnection.getDefaultHostnameVerifier().verify(host, socket.getSession()))
                    throw new IOException("شهادة API-SSL غير موثوقة لهذا العنوان. لا يتم تجاوز التحقق من الشهادة.");
                List<String> login = new ArrayList<>();
                login.add("/login"); login.add("=name=" + username); login.add("=password=" + password);
                writeRouterSentence(socket, login);
                readRouterReply(socket);
                ready = true;
                return socket;
            } finally {
                if (!ready) try { socket.close(); } catch (Exception ignored) {}
            }
        }

        private String routerMapValue(Map<String, String> row, String key, String fallback) {
            String value = row == null ? null : row.get(key);
            return value == null ? fallback : value;
        }

        private List<Map<String, String>> routerRead(SSLSocket socket, String command) throws Exception {
            writeRouterSentence(socket, java.util.Collections.singletonList(command));
            return readRouterReply(socket);
        }

        private JSONArray routerRowsToJson(List<Map<String, String>> rows) throws Exception {
            JSONArray array = new JSONArray();
            for (Map<String, String> row : rows) {
                JSONObject item = new JSONObject();
                for (Map.Entry<String, String> entry : row.entrySet())
                    item.put(entry.getKey(), entry.getValue());
                array.put(item);
            }
            return array;
        }

        private long routerLong(Map<String, String> row, String key) {
            try { return Long.parseLong(row == null ? "" : row.get(key)); }
            catch (Exception ignored) { return 0L; }
        }

        @JavascriptInterface public String routerosReadInventory(String host, String username, String password) {
            try (SSLSocket socket = connectRouterApiSsl(host, username, password)) {
                List<Map<String, String>> identity = routerRead(socket, "/system/identity/print");
                List<Map<String, String>> resource = routerRead(socket, "/system/resource/print");
                List<Map<String, String>> board = routerRead(socket, "/system/routerboard/print");
                List<Map<String, String>> interfaces = routerRead(socket, "/interface/print");
                List<Map<String, String>> addresses = routerRead(socket, "/ip/address/print");
                List<Map<String, String>> routes = routerRead(socket, "/ip/route/print");
                List<Map<String, String>> services = routerRead(socket, "/ip/service/print");
                List<Map<String, String>> arp = routerRead(socket, "/ip/arp/print");
                List<Map<String, String>> leases = routerRead(socket, "/ip/dhcp-server/lease/print");
                List<Map<String, String>> neighbors = routerRead(socket, "/ip/neighbor/print");
                List<Map<String, String>> bridgeHosts = routerRead(socket, "/interface/bridge/host/print");
                List<Map<String, String>> bridgePorts = routerRead(socket, "/interface/bridge/port/print");

                JSONObject router = new JSONObject();
                router.put("identity", routerRowsToJson(identity));
                router.put("resource", routerRowsToJson(resource));
                router.put("routerboard", routerRowsToJson(board));
                router.put("interfaces", routerRowsToJson(interfaces));
                router.put("addresses", routerRowsToJson(addresses));
                router.put("routes", routerRowsToJson(routes));
                router.put("services", routerRowsToJson(services));
                router.put("arp", routerRowsToJson(arp));
                router.put("dhcp_leases", routerRowsToJson(leases));
                router.put("neighbors", routerRowsToJson(neighbors));
                router.put("bridge_hosts", routerRowsToJson(bridgeHosts));
                router.put("bridge_ports", routerRowsToJson(bridgePorts));
                String version = resource.isEmpty() ? "" : routerMapValue(resource.get(0), "version", "");
                router.put("routeros_family", version.startsWith("7") ? "7" : (version.startsWith("6.49") ? "6.49" : "unknown"));
                router.put("device_source_rows", arp.size() + leases.size()); router.put("arp_count", arp.size()); router.put("dhcp_lease_count", leases.size()); router.put("neighbor_count", neighbors.size()); router.put("bridge_host_count", bridgeHosts.size());

                JSONArray devices = new JSONArray();
                Map<String, JSONObject> byIp = new HashMap<>();
                for (Map<String, String> row : arp) {
                    String ip = row.get("address");
                    if (ip == null || ip.isEmpty()) continue;
                    JSONObject item = new JSONObject();
                    item.put("ip", ip); item.put("mac", routerMapValue(row, "mac-address", ""));
                    item.put("interface", routerMapValue(row, "interface", ""));
                    item.put("hostname", ""); item.put("source", "ARP");
                    item.put("reachable", "true".equals(row.get("complete")));
                    byIp.put(ip, item);
                }
                for (Map<String, String> row : leases) {
                    String ip = row.get("address");
                    if (ip == null || ip.isEmpty()) continue;
                    JSONObject item = byIp.get(ip);
                    if (item == null) {
                        item = new JSONObject(); item.put("ip", ip);
                        item.put("mac", routerMapValue(row, "mac-address", ""));
                        item.put("interface", routerMapValue(row, "interface", ""));
                        item.put("hostname", routerMapValue(row, "host-name", ""));
                        item.put("source", "DHCP"); item.put("reachable", "bound".equals(row.get("status")));
                        byIp.put(ip, item);
                    } else {
                        if (item.optString("mac", "").isEmpty()) item.put("mac", routerMapValue(row, "mac-address", ""));
                        if (item.optString("hostname", "").isEmpty()) item.put("hostname", routerMapValue(row, "host-name", ""));
                        item.put("source", "ARP + DHCP");
                    }
                    item.put("lease_status", routerMapValue(row, "status", ""));
                }
                for (Map<String, String> row : neighbors) {
                    String ip = routerMapValue(row, "address", "");
                    JSONObject item = byIp.get(ip);
                    if (item != null) {
                        item.put("neighbor_identity", routerMapValue(row, "identity", ""));
                        item.put("neighbor_platform", routerMapValue(row, "platform", ""));
                        item.put("neighbor_board", routerMapValue(row, "board", ""));
                        item.put("neighbor_version", routerMapValue(row, "version", ""));
                        if (item.optString("hostname", "").isEmpty()) item.put("hostname", routerMapValue(row, "identity", ""));
                        item.put("source", item.optString("source", "") + " + Neighbor discovery");
                    }
                }
                devices = new JSONArray();
                for (JSONObject item : byIp.values()) devices.put(item);
                JSONArray trafficInterfaces = new JSONArray();
                JSONArray portInventory = new JSONArray();
                for (Map<String, String> row : interfaces) {
                    String name = routerMapValue(row, "name", "");
                    long rx = routerLong(row, "rx-byte"), tx = routerLong(row, "tx-byte");
                    if (row.containsKey("rx-byte") || row.containsKey("tx-byte")) {
                        JSONObject counter = new JSONObject();
                        counter.put("name", name); counter.put("type", routerMapValue(row, "type", ""));
                        counter.put("running", routerMapValue(row, "running", ""));
                        counter.put("disabled", routerMapValue(row, "disabled", ""));
                        counter.put("mac_address", routerMapValue(row, "mac-address", ""));
                        counter.put("mtu", routerMapValue(row, "mtu", ""));
                        counter.put("comment", routerMapValue(row, "comment", ""));
                        counter.put("rx_bytes", row.containsKey("rx-byte") ? rx : JSONObject.NULL); counter.put("tx_bytes", row.containsKey("tx-byte") ? tx : JSONObject.NULL);
                        trafficInterfaces.put(counter);
                    }
                    String bridge = "", pvid = "", hw = "";
                    for (Map<String, String> configured : bridgePorts) if (name.equals(configured.get("interface"))) {
                        bridge = routerMapValue(configured, "bridge", "");
                        pvid = routerMapValue(configured, "pvid", "");
                        hw = routerMapValue(configured, "hw", "");
                        break;
                    }
                    int learned = 0;
                    for (Map<String, String> learnedHost : bridgeHosts)
                        if (name.equals(learnedHost.get("on-interface"))) learned++;
                    JSONObject port = new JSONObject();
                    port.put("name", name); port.put("type", routerMapValue(row, "type", ""));
                    port.put("running", routerMapValue(row, "running", ""));
                    port.put("disabled", routerMapValue(row, "disabled", ""));
                    port.put("mac_address", routerMapValue(row, "mac-address", ""));
                    port.put("mtu", routerMapValue(row, "mtu", ""));
                    port.put("comment", routerMapValue(row, "comment", ""));
                    port.put("bridge", bridge); port.put("pvid", pvid); port.put("hw_offload", hw);
                    port.put("learned_mac_count", learned); port.put("rx_bytes", row.containsKey("rx-byte") ? rx : JSONObject.NULL); port.put("tx_bytes", row.containsKey("tx-byte") ? tx : JSONObject.NULL);
                    portInventory.put(port);
                }
                JSONObject traffic = new JSONObject();
                traffic.put("source", "RouterOS interface counters"); traffic.put("unit", "bytes");
                traffic.put("sampled_at", System.currentTimeMillis() / 1000.0);
                traffic.put("rate_available", false); traffic.put("interfaces", trafficInterfaces);
                traffic.put("note", "تُحسب Mbps من فرق عينتين زمنيتين.");
                JSONObject result = new JSONObject();
                result.put("router", router); result.put("devices", devices);
                result.put("canonical_devices", devices); result.put("device_count", devices.length());
                result.put("port_inventory", portInventory); result.put("port_count", portInventory.length());
                result.put("traffic", traffic); result.put("host", host);
                result.put("transport", "API-SSL"); result.put("read_only", true);
                result.put("credential_storage", "Android Keystore فقط عند اختيار الحفظ");
                return result.toString();
            } catch (Exception e) {
                return managementError("تعذر قراءة RouterOS عبر API-SSL. تحقق من الصلاحيات وثقة الشهادة واتصال الهاتف بالشبكة.");
            }
        }

        private void routerSetIdentity(SSLSocket socket, String name) throws Exception {
            List<String> words = new ArrayList<>();
            words.add("/system/identity/set"); words.add("=name=" + name);
            writeRouterSentence(socket, words); readRouterReply(socket);
        }

        private void routerSetInterfaceComment(SSLSocket socket, String id, String comment) throws Exception {
            List<String> words = new ArrayList<>();
            words.add("/interface/set"); words.add("=.id=" + id); words.add("=comment=" + comment);
            writeRouterSentence(socket, words); readRouterReply(socket);
        }

        private void auditRouterManagement(String host, String action, String outcome, boolean verified) {
            try {
                android.content.SharedPreferences prefs = getSharedPreferences("netsora_management_audit_v1", MODE_PRIVATE);
                JSONArray current = new JSONArray(prefs.getString("records", "[]"));
                JSONArray next = new JSONArray();
                JSONObject row = new JSONObject();
                row.put("at", System.currentTimeMillis()); row.put("target", host);
                row.put("action", action); row.put("outcome", outcome); row.put("verified", verified);
                next.put(row);
                for (int i = 0; i < current.length() && i < 49; i++) next.put(current.get(i));
                prefs.edit().putString("records", next.toString()).apply();
            } catch (Exception ignored) {}
        }

        private String managementError(String message) {
            JSONObject out = new JSONObject();
            try { out.put("error", message); } catch (Exception ignored) {}
            return out.toString();
        }

        @JavascriptInterface public String routerosManagementPreview(String host, String username,
                String password, String action, String name, String iface, String comment) {
            try {
                boolean rename = "routeros.identity.rename".equals(action);
                boolean setComment = "routeros.interface.set_comment".equals(action);
                if (!rename && !setComment) return managementError("هذا الإجراء غير متاح لهذا الموصل.");
                String desired = rename ? name : comment;
                if (!safeManagementText(desired, rename ? 64 : 255)
                        || (setComment && !safeManagementText(iface, 128)))
                    return managementError("القيمة الجديدة أو اسم الواجهة غير صالح.");
                String before = "", interfaceId = "";
                try (SSLSocket socket = connectRouterApiSsl(host, username, password)) {
                    if (rename) {
                        List<Map<String, String>> rows = routerRead(socket, "/system/identity/print");
                        if (rows.isEmpty()) throw new IOException("تعذر قراءة هوية الراوتر.");
                        before = routerMapValue(rows.get(0), "name", "");
                    } else {
                        List<Map<String, String>> rows = routerRead(socket, "/interface/print");
                        Map<String, String> found = null;
                        for (Map<String, String> row : rows) if (iface.equals(row.get("name"))) {
                            if (found != null) throw new IOException("اسم الواجهة غير فريد.");
                            found = row;
                        }
                        if (found == null || found.get(".id") == null)
                            throw new IOException("لم يتم العثور على الواجهة المحددة بدقة.");
                        interfaceId = found.get(".id");
                        before = routerMapValue(found, "comment", "");
                    }
                }
                if (before.equals(desired)) return managementError("القيمة الحالية مطابقة للقيمة الجديدة.");
                RouterProposal proposal = new RouterProposal();
                proposal.id = UUID.randomUUID().toString().replace("-", "");
                proposal.host = host; proposal.username = username; proposal.action = action;
                proposal.interfaceId = interfaceId; proposal.interfaceName = setComment ? iface : "";
                proposal.beforeValue = before; proposal.afterValue = desired;
                proposal.expiresAt = android.os.SystemClock.elapsedRealtime() + 180000L;
                synchronized (routerProposals) {
                    java.util.Iterator<Map.Entry<String, RouterProposal>> it = routerProposals.entrySet().iterator();
                    while (it.hasNext()) if (it.next().getValue().expiresAt <= android.os.SystemClock.elapsedRealtime()) it.remove();
                    if (routerProposals.size() >= 128) routerProposals.clear();
                    routerProposals.put(proposal.id, proposal);
                }
                JSONObject out = new JSONObject();
                out.put("proposal_id", proposal.id); out.put("adapter", "Android RouterOS API-SSL");
                out.put("target", host); out.put("action", action);
                out.put("title", rename ? "تغيير اسم الراوتر" : "تعديل وصف الواجهة");
                out.put("risk", "low");
                out.put("description", rename
                        ? "تغيير اسم الهوية الظاهر في RouterOS فقط؛ لا يغيّر التوجيه أو المنافذ."
                        : "تغيير حقل التعليق للواجهة المحددة فقط؛ لا يغيّر حالة المنفذ أو حركته.");
                JSONObject change = new JSONObject(); change.put("field", rename ? "name" : "comment");
                change.put("before", before); change.put("after", desired); out.put("change", change);
                JSONObject rollback = new JSONObject(); rollback.put("available", true); rollback.put("value", before); out.put("rollback", rollback);
                out.put("approval_required", true); out.put("expires_in_seconds", 180);
                out.put("note", "لم يتم تنفيذ أي تغيير. هذه معاينة فقط؛ التنفيذ يحتاج موافقتك الصريحة.");
                return out.toString();
            } catch (Exception e) {
                return managementError("تعذر إعداد المعاينة. تحقق من اتصال API-SSL، وصلاحية القراءة، وثقة شهادة الراوتر.");
            }
        }

        @JavascriptInterface public String routerosManagementExecute(String proposalId, String host,
                String username, String password) {
            RouterProposal proposal;
            synchronized (routerProposals) {
                proposal = routerProposals.get(proposalId);
                if (proposal == null || proposal.expiresAt <= android.os.SystemClock.elapsedRealtime()) {
                    routerProposals.remove(proposalId);
                    return managementError("انتهت الموافقة أو استُخدمت سابقاً. أعد إنشاء المعاينة.");
                }
                if (!proposal.host.equals(host) || !proposal.username.equals(username))
                    return managementError("الموافقة مرتبطة بالراوتر وحساب المستخدم الأصلي.");
                routerProposals.remove(proposalId);
            }
            boolean rename = "routeros.identity.rename".equals(proposal.action);
            String expectedField = rename ? "name" : "comment";
            try {
                try (SSLSocket socket = connectRouterApiSsl(host, username, password)) {
                    String current;
                    if (rename) {
                        List<Map<String, String>> rows = routerRead(socket, "/system/identity/print");
                        current = rows.isEmpty() ? "" : routerMapValue(rows.get(0), "name", "");
                    } else {
                        List<Map<String, String>> rows = routerRead(socket, "/interface/print");
                        current = null;
                        for (Map<String, String> row : rows) if (proposal.interfaceId.equals(row.get(".id"))) {
                            current = routerMapValue(row, "comment", ""); break;
                        }
                        if (current == null) throw new IOException("الواجهة المحددة لم تعد موجودة.");
                    }
                    if (!proposal.beforeValue.equals(current)) {
                        auditRouterManagement(host, proposal.action, "stale_preview", false);
                        return managementError("تغيّرت بيانات الراوتر منذ المعاينة. لم يتم تنفيذ التغيير؛ أنشئ معاينة جديدة.");
                    }
                    if (rename) routerSetIdentity(socket, proposal.afterValue);
                    else routerSetInterfaceComment(socket, proposal.interfaceId, proposal.afterValue);
                }
                String after;
                try (SSLSocket verify = connectRouterApiSsl(host, username, password)) {
                    if (rename) {
                        List<Map<String, String>> rows = routerRead(verify, "/system/identity/print");
                        after = rows.isEmpty() ? "" : routerMapValue(rows.get(0), expectedField, "");
                    } else {
                        List<Map<String, String>> rows = routerRead(verify, "/interface/print");
                        after = null;
                        for (Map<String, String> row : rows) if (proposal.interfaceId.equals(row.get(".id"))) {
                            after = routerMapValue(row, expectedField, ""); break;
                        }
                    }
                }
                if (proposal.afterValue.equals(after)) {
                    JSONObject out = new JSONObject(); out.put("executed", true); out.put("verified", true);
                    out.put("target", host); out.put("action", proposal.action);
                    out.put("before", proposal.beforeValue); out.put("after", after);
                    out.put("rollback_available", true);
                    out.put("note", "تم التنفيذ والتحقق بقراءة القيمة الجديدة من الراوتر.");
                    auditRouterManagement(host, proposal.action, "success", true);
                    return out.toString();
                }
                boolean restored = false;
                try (SSLSocket rollback = connectRouterApiSsl(host, username, password)) {
                    if (rename) routerSetIdentity(rollback, proposal.beforeValue);
                    else routerSetInterfaceComment(rollback, proposal.interfaceId, proposal.beforeValue);
                }
                try (SSLSocket verifyRollback = connectRouterApiSsl(host, username, password)) {
                    String restoredValue;
                    if (rename) {
                        List<Map<String, String>> rows = routerRead(verifyRollback, "/system/identity/print");
                        restoredValue = rows.isEmpty() ? "" : routerMapValue(rows.get(0), "name", "");
                    } else {
                        List<Map<String, String>> rows = routerRead(verifyRollback, "/interface/print");
                        restoredValue = null;
                        for (Map<String, String> row : rows) if (proposal.interfaceId.equals(row.get(".id"))) {
                            restoredValue = routerMapValue(row, "comment", ""); break;
                        }
                    }
                    restored = proposal.beforeValue.equals(restoredValue);
                } catch (Exception ignored) {}
                auditRouterManagement(host, proposal.action, restored ? "rolled_back" : "rollback_unverified", restored);
                return managementError(restored
                        ? "لم يتم تأكيد التغيير؛ تمت استعادة القيمة السابقة والتحقق منها."
                        : "لم يتم تأكيد التغيير أو التراجع. افحص القيمة الحالية يدوياً قبل أي محاولة أخرى.");
            } catch (Exception e) {
                auditRouterManagement(host, proposal.action, "failed", false);
                return managementError("تعذر التنفيذ أو التحقق. تحقق من صلاحية الكتابة والاتصال؛ لا تفترض نجاح التغيير.");
            }
        }

        // Credential vault: AES-256-GCM with a non-exportable Android Keystore key.
        // Values are encrypted before SharedPreferences; no plaintext is persisted.
        private static final String VAULT_PREFS = "netsora_secure_vault_v1";
        private static final String VAULT_KEY = "netsora_credential_master_v1";

        private SecretKey vaultKey() throws Exception {
            KeyStore store = KeyStore.getInstance("AndroidKeyStore");
            store.load(null);
            java.security.Key existing = store.getKey(VAULT_KEY, null);
            if (existing instanceof SecretKey) return (SecretKey) existing;
            KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
            generator.init(new KeyGenParameterSpec.Builder(VAULT_KEY,
                    KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256)
                    .setRandomizedEncryptionRequired(true)
                    .build());
            return generator.generateKey();
        }

        private boolean validVaultId(String id) {
            return id != null && id.matches("[A-Za-z0-9._:-]{1,96}");
        }

        @JavascriptInterface public String saveCredential(String id, String json) {
            try {
                if (!validVaultId(id) || json == null || json.length() > 32768) return "invalid";
                Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
                cipher.init(Cipher.ENCRYPT_MODE, vaultKey());
                byte[] encrypted = cipher.doFinal(json.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                String packed = Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP) + ":"
                        + Base64.encodeToString(encrypted, Base64.NO_WRAP);
                getSharedPreferences(VAULT_PREFS, MODE_PRIVATE).edit().putString(id, packed).apply();
                return "saved";
            } catch (Exception e) { return "error"; }
        }

        @JavascriptInterface public String loadCredential(String id) {
            try {
                if (!validVaultId(id)) return "";
                String packed = getSharedPreferences(VAULT_PREFS, MODE_PRIVATE).getString(id, "");
                if (packed.isEmpty()) return "";
                String[] parts = packed.split(":", 2);
                if (parts.length != 2) return "";
                byte[] iv = Base64.decode(parts[0], Base64.NO_WRAP);
                byte[] encrypted = Base64.decode(parts[1], Base64.NO_WRAP);
                Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
                cipher.init(Cipher.DECRYPT_MODE, vaultKey(), new GCMParameterSpec(128, iv));
                return new String(cipher.doFinal(encrypted), java.nio.charset.StandardCharsets.UTF_8);
            } catch (Exception e) { return ""; }
        }

        @JavascriptInterface public boolean deleteCredential(String id) {
            if (!validVaultId(id)) return false;
            return getSharedPreferences(VAULT_PREFS, MODE_PRIVATE).edit().remove(id).commit();
        }

        @JavascriptInterface public boolean hasCredential(String id) {
            return validVaultId(id) && getSharedPreferences(VAULT_PREFS, MODE_PRIVATE).contains(id);
        }
        @JavascriptInterface public String version() { return "2.5.10-android-native"; }

        @JavascriptInterface public String pingStats(String ip, int count) {
            JSONObject out = new JSONObject();
            try {
                if (!isPrivateIPv4(ip) || count < 1 || count > 10) {
                    out.put("error", "أدخل عنوان IPv4 خاصاً وعدد محاولات من 1 إلى 10");
                    return out.toString();
                }
                JSONArray samples = new JSONArray();
                int received = 0;
                for (int i = 0; i < count; i++) {
                    long start = android.os.SystemClock.elapsedRealtimeNanos();
                    boolean ok = InetAddress.getByName(ip).isReachable(1500);
                    double ms = (android.os.SystemClock.elapsedRealtimeNanos() - start) / 1000000.0;
                    if (ok) { samples.put(Math.round(ms * 100.0) / 100.0); received++; }
                }
                double min = Double.MAX_VALUE, max = 0, sum = 0;
                for (int i = 0; i < samples.length(); i++) {
                    double v = samples.optDouble(i); min = Math.min(min, v); max = Math.max(max, v); sum += v;
                }
                out.put("ip", ip); out.put("sent", count); out.put("received", received);
                out.put("lost", count - received); out.put("packet_loss_percent", (count - received) * 100.0 / count);
                out.put("min_ms", received == 0 ? JSONObject.NULL : min);
                out.put("max_ms", received == 0 ? JSONObject.NULL : max);
                out.put("avg_ms", received == 0 ? JSONObject.NULL : Math.round(sum / received * 100.0) / 100.0);
                out.put("status", received > 0 ? "يستجيب" : "لم يرد على اختبار الوصول");
                out.put("method", "Android InetAddress.isReachable");
                out.put("note", "قد يستخدم Android ICMP أو آلية بديلة؛ عدم الرد لا يثبت توقف الجهاز، فقد يكون الاختبار محجوباً.");
            } catch (Exception e) {
                try { out.put("error", "تعذر تنفيذ Ping: " + e.getMessage()); } catch (Exception ignored) {}
            }
            return out.toString();
        }

        @JavascriptInterface public void speedTestAsync() {
            new Thread(() -> {
                String result = speedTest();
                mainHandler.post(() -> {
                    if (webView != null) webView.evaluateJavascript(
                        "if(window.onNativeSpeedTestResult)window.onNativeSpeedTestResult(" + JSONObject.quote(result) + ")", null);
                });
            }, "netsora-speed-test").start();
        }

        @JavascriptInterface public void pingAsync(String ip, int count) {
            new Thread(() -> {
                String result = pingStats(ip, count);
                mainHandler.post(() -> {
                    if (webView != null) webView.evaluateJavascript(
                        "if(window.onNativePingResult)window.onNativePingResult(" + JSONObject.quote(result) + ")", null);
                });
            }, "netsora-ping").start();
        }

        @JavascriptInterface public String speedTest() {
            JSONObject out = new JSONObject();
            try {
                long start = android.os.SystemClock.elapsedRealtime();
                HttpURLConnection latencyConn = (HttpURLConnection) new URL("https://speed.cloudflare.com/cdn-cgi/trace").openConnection();
                latencyConn.setConnectTimeout(8000); latencyConn.setReadTimeout(8000);
                latencyConn.setRequestProperty("User-Agent", "NETSORA-AI-Android/1.0");
                latencyConn.getResponseCode();
                try (java.io.InputStream in = latencyConn.getInputStream()) { byte[] b = new byte[1024]; while (in.read(b) != -1) {} }
                latencyConn.disconnect();
                double latency = android.os.SystemClock.elapsedRealtime() - start;

                int downloadSize = 5 * 1024 * 1024;
                HttpURLConnection down = (HttpURLConnection) new URL("https://speed.cloudflare.com/__down?bytes=" + downloadSize).openConnection();
                down.setConnectTimeout(10000); down.setReadTimeout(20000);
                down.setRequestProperty("User-Agent", "NETSORA-AI-Android/1.0");
                long downStart = android.os.SystemClock.elapsedRealtimeNanos();
                int downloaded = 0;
                try (java.io.InputStream in = down.getInputStream()) {
                    byte[] buffer = new byte[65536]; int n;
                    while ((n = in.read(buffer)) != -1) {
                        downloaded += n;
                        if (downloaded > 6 * 1024 * 1024) throw new java.io.IOException("Download size limit exceeded");
                    }
                } finally { down.disconnect(); }
                double downSeconds = Math.max((android.os.SystemClock.elapsedRealtimeNanos() - downStart) / 1e9, 0.001);

                int uploadSize = 1024 * 1024;
                byte[] payload = new byte[uploadSize];
                HttpURLConnection up = (HttpURLConnection) new URL("https://speed.cloudflare.com/__up").openConnection();
                up.setConnectTimeout(10000); up.setReadTimeout(20000); up.setRequestMethod("POST");
                up.setDoOutput(true); up.setFixedLengthStreamingMode(uploadSize);
                up.setRequestProperty("Content-Type", "application/octet-stream");
                up.setRequestProperty("User-Agent", "NETSORA-AI-Android/1.0");
                long upStart = android.os.SystemClock.elapsedRealtimeNanos();
                try (java.io.OutputStream os = up.getOutputStream()) { os.write(payload); }
                int upCode = up.getResponseCode();
                java.io.InputStream upStream = upCode >= 400 ? up.getErrorStream() : up.getInputStream();
                if (upStream != null) { try (java.io.InputStream in = upStream) { byte[] b = new byte[1024]; while (in.read(b) != -1) {} } }
                up.disconnect();
                double upSeconds = Math.max((android.os.SystemClock.elapsedRealtimeNanos() - upStart) / 1e9, 0.001);
                out.put("download_mbps", Math.round(downloaded * 8.0 / downSeconds / 1000000.0 * 100.0) / 100.0);
                out.put("upload_mbps", Math.round(uploadSize * 8.0 / upSeconds / 1000000.0 * 100.0) / 100.0);
                out.put("latency_ms", Math.round(latency * 100.0) / 100.0);
                out.put("server", "Cloudflare speed.cloudflare.com");
                out.put("download_bytes", downloaded); out.put("upload_bytes", uploadSize);
                out.put("note", "القياس من اتصال هذا الهاتف؛ تتأثر النتيجة بالواي فاي وبعد الخادم وحركة الشبكة.");
            } catch (Exception e) {
                try { out.put("error", "تعذر قياس السرعة: " + e.getMessage()); } catch (Exception ignored) {}
            }
            return out.toString();
        }

        private boolean isPrivateIPv4(String ip) {
            if (ip == null || !ip.matches("\\d{1,3}(\\.\\d{1,3}){3}")) return false;
            try {
                String[] p = ip.split("\\.");
                int a = Integer.parseInt(p[0]), b = Integer.parseInt(p[1]);
                for (String part : p) if (Integer.parseInt(part) > 255) return false;
                return a == 10 || (a == 172 && b >= 16 && b <= 31) || (a == 192 && b == 168);
            } catch (Exception e) { return false; }
        }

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
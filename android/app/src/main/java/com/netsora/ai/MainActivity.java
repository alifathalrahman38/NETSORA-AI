package com.netsora.ai;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebResourceRequest;
import android.content.Intent;
import android.net.Uri;
import android.view.ViewGroup;
import org.json.JSONArray;
import org.json.JSONObject;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class MainActivity extends Activity {
    private WebView webView;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private static final String HOME = "https://alifathalrahman38.github.io/NETSORA-AI/";
    private static final int[] PORTS = {80, 443, 22, 554, 8291, 9100, 3389, 5000, 8080};

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        webView = new WebView(this);
        webView.setLayoutParams(new ViewGroup.LayoutParams(-1, -1));
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setLoadsImagesAutomatically(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        webView.addJavascriptInterface(new NativeBridge(), "NetsoraNative");
        webView.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if ("alifathalrahman38.github.io".equals(uri.getHost()) && "https".equals(uri.getScheme())) return false;
                startActivity(new Intent(Intent.ACTION_VIEW, uri));
                return true;
            }
        });
        webView.setWebChromeClient(new WebChromeClient());
        setContentView(webView);
        if (state == null) webView.loadUrl(HOME); else webView.restoreState(state);
    }

    private class NativeBridge {
        @JavascriptInterface public String version() { return "0.2.0-android-native"; }

        @JavascriptInterface public void startDiscovery(final String cidr) {
            final String base;
            try { base = validateCidr(cidr); }
            catch (Exception e) {
                deliverError(e.getMessage());
                return;
            }
            new Thread(() -> scan24(base), "netsora-scan").start();
        }
    }

    private String validateCidr(String cidr) throws Exception {
        if (cidr == null || !cidr.matches("\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}/24"))
            throw new Exception("نسخة الهاتف الحالية تفحص شبكة IPv4 واحدة /24 فقط.");
        String ip = cidr.substring(0, cidr.indexOf('/'));
        String[] p = ip.split("\\.");
        int[] n = new int[4];
        for (int i=0;i<4;i++) { n[i]=Integer.parseInt(p[i]); if(n[i]<0||n[i]>255) throw new Exception("عنوان الشبكة غير صحيح."); }
        if (n[3] != 0) throw new Exception("اكتب عنوان الشبكة بصيغة مثل 192.168.1.0/24.");
        boolean privateRange = n[0] == 10
            || (n[0] == 172 && n[1] >= 16 && n[1] <= 31)
            || (n[0] == 192 && n[1] == 168);
        if (!privateRange) throw new Exception("الفحص من الهاتف مسموح فقط داخل نطاق IPv4 خاص: 10.x.x.x أو 172.16-31.x.x أو 192.168.x.x.");
        return n[0]+"."+n[1]+"."+n[2]+".";
    }

    private void scan24(String base) {
        final JSONArray devices = new JSONArray();
        final AtomicInteger completed = new AtomicInteger(0);
        final CountDownLatch latch = new CountDownLatch(254);
        ExecutorService pool = Executors.newFixedThreadPool(32);
        for (int host=1; host<=254; host++) {
            final String ip = base + host;
            pool.execute(() -> {
                try {
                    JSONArray open = new JSONArray();
                    boolean alive = false;
                    try { alive = InetAddress.getByName(ip).isReachable(180); } catch (Exception ignored) {}
                    for (int port : PORTS) {
                        try (Socket s = new Socket()) {
                            s.connect(new InetSocketAddress(ip, port), 140);
                            open.put(port); alive = true;
                        } catch (Exception ignored) {}
                    }
                    if (alive) {
                        try {
                            JSONObject d = new JSONObject();
                            d.put("ip", ip);
                            d.put("hostname", reverseName(ip));
                            d.put("mac", "");
                            d.put("vendor", "غير معروف — Android لا يتيح MAC لكل الأجهزة");
                            d.put("type", classify(open));
                            d.put("confidence", open.length() > 0 ? 0.55 : 0.2);
                            d.put("open_ports", open);
                            JSONArray evidence = new JSONArray();
                            if (open.length() > 0) evidence.put("استجابة TCP للمنافذ المرصودة");
                            else evidence.put("استجابة ICMP محتملة؛ يلزم التحقق");
                            d.put("evidence", evidence);
                            synchronized (devices) { devices.put(d); }
                        } catch (org.json.JSONException ignored) {}
                    }
                } finally { completed.incrementAndGet(); latch.countDown(); }
            });
        }
        try { latch.await(90, TimeUnit.SECONDS); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        pool.shutdownNow();
        JSONObject result = new JSONObject();
        try {
            result.put("devices", devices);
            result.put("scanned", completed.get());
            result.put("cidr", base + "0/24");
            result.put("engine", "Android native TCP/ICMP discovery");
            result.put("note", "MAC/OUI وSNMP وواجهات الشركات غير متاحة في هذا الفحص الأولي.");
        } catch (Exception ignored) {}
        final String payload = result.toString();
        mainHandler.post(() -> webView.evaluateJavascript("window.onNativeDiscoveryResult(" + JSONObject.quote(payload) + ")", null));
    }

    private String reverseName(String ip) {
        try {
            String name = InetAddress.getByName(ip).getCanonicalHostName();
            return name.equals(ip) ? "" : name;
        } catch (Exception e) { return ""; }
    }

    private String classify(JSONArray ports) {
        boolean camera = has(ports, 554);
        if (camera) return "كاميرا / NVR محتمل";
        if (has(ports, 8291)) return "MikroTik محتمل";
        if (has(ports, 9100)) return "طابعة محتملة";
        if (has(ports, 3389) || has(ports, 445)) return "Windows / كمبيوتر محتمل";
        if (has(ports, 22) && (has(ports, 80) || has(ports, 443))) return "خادم / راوتر محتمل";
        if (has(ports, 80) || has(ports, 443) || has(ports, 8080)) return "واجهة ويب — نوع غير مؤكد";
        return "جهاز شبكة — النوع غير مؤكد";
    }
    private boolean has(JSONArray a, int v) { for(int i=0;i<a.length();i++) if(a.optInt(i)==v) return true; return false; }

    private void deliverError(String message) {
        JSONObject o = new JSONObject();
        try { o.put("error", message); } catch(Exception ignored) {}
        final String payload = o.toString();
        mainHandler.post(() -> webView.evaluateJavascript("window.onNativeDiscoveryResult(" + JSONObject.quote(payload) + ")", null));
    }

    @Override protected void onSaveInstanceState(Bundle out) { webView.saveState(out); super.onSaveInstanceState(out); }
    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack(); else super.onBackPressed();
    }
}
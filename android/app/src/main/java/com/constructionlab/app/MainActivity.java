package com.constructionlab.app;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.print.PageRange;
import android.print.PrintAttributes;
import android.print.PrintDocumentAdapter;
import android.print.PrintManager;
import android.provider.MediaStore;
import android.text.InputType;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

/**
 * ئەپی مۆبایلی «تاقیگە» — پەنجەرەیەک بۆ بەرنامەی سەر کۆمپیوتەری ئۆفیس (دۆخی تۆڕ / LAN).
 * هەموو داتا و ئەرشیف و باکئەپ لەسەر کۆمپیوتەرەکە دەمێننەوە؛ مۆبایل تەنها نیشان دەدات و دەنووسێت.
 */
public class MainActivity extends Activity {
    private static final String PREFS = "lab";
    private static final String KEY_URL = "server_url";
    private static final int REQ_FILE = 41;
    private static final int DEFAULT_PORT = 8765;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private SharedPreferences prefs;
    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private Uri cameraUri;
    private TextView statusView;
    private EditText addressInput;

    // ------------------------------------------------------------------ lifecycle
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        getWindow().setStatusBarColor(Color.parseColor("#0f172a"));
        String url = prefs.getString(KEY_URL, null);
        if (url == null) showSetup(null, null);
        else openWeb(url);
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.getParent() != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    // ------------------------------------------------------------------ setup screen
    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void showSetup(String message, String prefill) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        box.setPadding(dp(24), dp(40), dp(24), dp(24));
        box.setBackgroundColor(Color.parseColor("#f8fafc"));

        TextView title = new TextView(this);
        title.setText("تاقیگەی مەوادی بیناسازی");
        title.setTextSize(22);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextColor(Color.parseColor("#0f172a"));
        box.addView(title);

        TextView info = new TextView(this);
        info.setText("بۆ بەکارهێنانی ئەپ:\n"
                + "١. لە کۆمپیوتەری ئۆفیس بەرنامەکە بکەرەوە و لە ڕێکخستنەکان ← تۆڕ «ڕێگەدان بە کۆمپیوتەرەکانی تر» چالاک بکە.\n"
                + "٢. مۆبایلەکەت لەسەر هەمان Wi-Fi ی ئۆفیس بێت.\n"
                + "٣. «گەڕانی خۆکار» دابگرە یان ناونیشانەکە بنووسە (لە ڕێکخستنەکان ← تۆڕ دەینووسێت).\n\n"
                + "ئەگەر سێرڤەری ئینتەرنێتت هەیە، ناونیشانەکەی بنووسە (بۆ نموونە taqiga-name.duckdns.org) — لە هەموو شوێنێک کار دەکات.");
        info.setTextSize(15);
        info.setTextColor(Color.parseColor("#334155"));
        info.setLineSpacing(dp(4), 1f);
        info.setPadding(0, dp(16), 0, dp(16));
        box.addView(info);

        addressInput = new EditText(this);
        addressInput.setHint("taqiga-name.duckdns.org");
        addressInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        addressInput.setTextDirection(View.TEXT_DIRECTION_LTR);
        addressInput.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        addressInput.setSingleLine(true);
        addressInput.setTextSize(18);
        String saved = prefill != null ? prefill : prefs.getString(KEY_URL, "");
        if (saved != null) addressInput.setText(saved.replace("http://", "").replaceAll("/$", ""));
        box.addView(addressInput);

        Button connect = new Button(this);
        connect.setText("پەیوەندیکردن");
        connect.setOnClickListener(v -> tryConnect(addressInput.getText().toString()));
        box.addView(connect);

        Button scan = new Button(this);
        scan.setText("گەڕانی خۆکار بۆ کۆمپیوتەری ئۆفیس");
        scan.setOnClickListener(v -> discover());
        box.addView(scan);

        statusView = new TextView(this);
        statusView.setTextSize(15);
        statusView.setPadding(0, dp(16), 0, 0);
        if (message != null) {
            statusView.setText(message);
            statusView.setTextColor(Color.parseColor("#b91c1c"));
        }
        box.addView(statusView);

        ScrollView scroll = new ScrollView(this);
        scroll.addView(box);
        setContentView(scroll);
    }

    private void status(String text, boolean error) {
        ui.post(() -> {
            if (statusView == null) return;
            statusView.setText(text);
            statusView.setTextColor(Color.parseColor(error ? "#b91c1c" : "#334155"));
        });
    }

    /** «192.168.1.10» ← «http://192.168.1.10:8765/» */
    private static String normalize(String raw) {
        String s = toLatinDigits(raw == null ? "" : raw.trim());
        if (s.isEmpty()) return null;
        if (!s.startsWith("http://") && !s.startsWith("https://")) s = "http://" + s;
        Uri u = Uri.parse(s);
        String host = u.getHost();
        if (host == null || host.isEmpty()) return null;
        // ناونیشانی ئینتەرنێت (وەک taqiga.duckdns.org) ← https بەبێ پۆرت؛ ئایپی ناوخۆ ← پۆرتی 8765
        boolean isIp = host.matches("^[0-9.]+$");
        if (!isIp && !raw.trim().startsWith("http://")) {
            return "https://" + host + (u.getPort() > 0 ? ":" + u.getPort() : "") + "/";
        }
        int port = u.getPort() > 0 ? u.getPort() : (isIp ? DEFAULT_PORT : -1);
        return u.getScheme() + "://" + host + (port > 0 ? ":" + port : "") + "/";
    }

    private static String toLatinDigits(String s) {
        StringBuilder b = new StringBuilder();
        for (char c : s.toCharArray()) {
            if (c >= '٠' && c <= '٩') b.append((char) ('0' + (c - '٠')));
            else if (c >= '۰' && c <= '۹') b.append((char) ('0' + (c - '۰')));
            else if (c == '٫') b.append('.');
            else b.append(c);
        }
        return b.toString();
    }

    /** ئایا لەم ناونیشانەدا بەرنامەی تاقیگە کاردەکات؟ */
    private static boolean isLabServer(String base, int timeoutMs) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(base + "api/health").openConnection();
            c.setConnectTimeout(timeoutMs);
            c.setReadTimeout(timeoutMs * 2);
            if (c.getResponseCode() != 200) return false;
            BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"));
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = r.readLine()) != null) sb.append(line);
            return sb.toString().contains("ConstructionLab");
        } catch (Exception e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    private void tryConnect(String raw) {
        final String base = normalize(raw);
        if (base == null) {
            status("ناونیشان بنووسە، بۆ نموونە 192.168.1.10:8765", true);
            return;
        }
        status("پەیوەندی دەکرێت…", false);
        new Thread(() -> {
            boolean ok = isLabServer(base, 4000);
            ui.post(() -> {
                if (ok) {
                    prefs.edit().putString(KEY_URL, base).apply();
                    openWeb(base);
                } else {
                    status("پەیوەندی نەکرا بە " + base + "\nدڵنیابە: بەرنامەکە لەسەر کۆمپیوتەرەکە کراوەیە، دۆخی تۆڕ چالاکە، و مۆبایل لەسەر هەمان Wi-Fi ـیە.", true);
                }
            });
        }).start();
    }

    /** گەڕان لە هەموو ناونیشانەکانی تۆڕی Wi-Fi (x.x.x.1 تا 254) بۆ پۆرتی 8765 */
    private void discover() {
        final String prefix = localPrefix();
        if (prefix == null) {
            status("مۆبایل بە Wi-Fi ـەوە نەبەستراوە.", true);
            return;
        }
        status("گەڕان لە تۆڕی " + prefix + "x …", false);
        new Thread(() -> {
            ExecutorService pool = Executors.newFixedThreadPool(48);
            AtomicReference<String> found = new AtomicReference<>(null);
            AtomicBoolean done = new AtomicBoolean(false);
            for (int i = 1; i <= 254; i++) {
                final String base = "http://" + prefix + i + ":" + DEFAULT_PORT + "/";
                pool.execute(() -> {
                    if (done.get()) return;
                    if (isLabServer(base, 700) && found.compareAndSet(null, base)) done.set(true);
                });
            }
            pool.shutdown();
            try {
                pool.awaitTermination(25, TimeUnit.SECONDS);
            } catch (InterruptedException ignored) {
            }
            final String f = found.get();
            ui.post(() -> {
                if (f != null) {
                    if (addressInput != null) addressInput.setText(f.replace("http://", "").replaceAll("/$", ""));
                    status("دۆزرایەوە: " + f, false);
                    prefs.edit().putString(KEY_URL, f).apply();
                    openWeb(f);
                } else {
                    status("هیچ کۆمپیوتەرێک نەدۆزرایەوە. دڵنیابە دۆخی تۆڕ لە بەرنامەکەدا چالاکە، یان ناونیشانەکە بە دەست بنووسە.", true);
                }
            });
        }).start();
    }

    private static String localPrefix() {
        try {
            List<NetworkInterface> ifs = Collections.list(NetworkInterface.getNetworkInterfaces());
            for (NetworkInterface ni : ifs) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress a : Collections.list(ni.getInetAddresses())) {
                    if (a instanceof Inet4Address && a.isSiteLocalAddress()) {
                        String ip = a.getHostAddress();
                        return ip.substring(0, ip.lastIndexOf('.') + 1);
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    // ------------------------------------------------------------------ web view
    private void openWeb(String base) {
        if (web == null) web = buildWebView(base);
        ViewGroup parent = (ViewGroup) web.getParent();
        if (parent != null) parent.removeView(web);
        setContentView(web);
        String current = web.getUrl();
        if (current == null || !current.startsWith(base)) web.loadUrl(base);
    }

    private WebView buildWebView(final String base) {
        WebView w = new WebView(this);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // ڕەشنووسی خۆکار و ڕێکخستنەکان (localStorage)
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setSupportZoom(true);
        s.setBuiltInZoomControls(true);
        s.setDisplayZoomControls(false);
        s.setTextZoom(100);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        CookieManager.getInstance().setAcceptCookie(true);
        w.addJavascriptInterface(new Bridge(), "LabAndroid");

        w.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri u = request.getUrl();
                String server = prefs.getString(KEY_URL, base);
                if (u.toString().startsWith(server)) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, u));   // لینکی دەرەکی ← وێبگەڕ
                } catch (ActivityNotFoundException ignored) {
                }
                return true;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    showSetup("پەیوەندی بە کۆمپیوتەری ئۆفیسەوە نەکرا.\nبەرنامەکە لەسەر کۆمپیوتەرەکە بکەرەوە و دووبارە «پەیوەندیکردن» دابگرە.",
                            prefs.getString(KEY_URL, base));
                }
            }
        });

        w.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                return openChooser(params);
            }
        });

        w.setDownloadListener((url, userAgent, contentDisposition, mimeType, length) -> {
            try {
                String name = URLUtil.guessFileName(url, contentDisposition, mimeType);
                DownloadManager.Request r = new DownloadManager.Request(Uri.parse(url));
                String cookies = CookieManager.getInstance().getCookie(url);
                if (cookies != null) r.addRequestHeader("Cookie", cookies);
                r.addRequestHeader("User-Agent", userAgent);
                r.setMimeType(mimeType);
                r.setTitle(name);
                r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
                } else {
                    r.setDestinationInExternalFilesDir(this, Environment.DIRECTORY_DOWNLOADS, name);
                }
                DownloadManager dm = (DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE);
                dm.enqueue(r);
                Toast.makeText(this, "داگرتن: " + name, Toast.LENGTH_SHORT).show();
            } catch (Exception e) {
                Toast.makeText(this, "داگرتن سەرکەوتوو نەبوو", Toast.LENGTH_LONG).show();
            }
        });
        return w;
    }

    // ------------------------------------------------------------------ file / camera
    private boolean openChooser(WebChromeClient.FileChooserParams params) {
        Intent pick = params.createIntent();
        if (params.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) {
            pick.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        }
        List<Intent> extra = new ArrayList<>();
        cameraUri = null;
        try {   // وێنەگرتن ڕاستەوخۆ بە کامێرا (بۆ وێنەی نموونە و ڕاپۆرت)
            File dir = new File(getCacheDir(), "camera");
            if (!dir.exists()) dir.mkdirs();
            File photo = File.createTempFile("photo_", ".jpg", dir);
            cameraUri = FileProvider.getUriForFile(this, getPackageName() + ".files", photo);
            Intent cam = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
            cam.putExtra(MediaStore.EXTRA_OUTPUT, cameraUri);
            cam.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            extra.add(cam);
        } catch (Exception ignored) {
            cameraUri = null;
        }
        Intent chooser = Intent.createChooser(pick, "فایل یان وێنە");
        if (!extra.isEmpty()) chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, extra.toArray(new Intent[0]));
        try {
            startActivityForResult(chooser, REQ_FILE);
            return true;
        } catch (ActivityNotFoundException e) {
            fileCallback = null;
            return false;
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_FILE || fileCallback == null) return;
        Uri[] result = null;
        if (resultCode == RESULT_OK) {
            if (data != null && data.getClipData() != null) {
                int n = data.getClipData().getItemCount();
                result = new Uri[n];
                for (int i = 0; i < n; i++) result[i] = data.getClipData().getItemAt(i).getUri();
            } else if (data != null && data.getData() != null) {
                result = new Uri[]{data.getData()};
            } else if (cameraUri != null) {
                result = new Uri[]{cameraUri};
            }
        }
        fileCallback.onReceiveValue(result);
        fileCallback = null;
    }

    // ------------------------------------------------------------------ JS bridge
    /** window.LabAndroid لە ناو بەرنامەکەدا: چاپکردن و گۆڕینی سێرڤەر */
    private class Bridge {
        @JavascriptInterface
        public void print() {
            ui.post(() -> {
                if (web == null) return;
                PrintManager pm = (PrintManager) getSystemService(Context.PRINT_SERVICE);
                final PrintDocumentAdapter inner = web.createPrintDocumentAdapter("ConstructionLab");
                PrintDocumentAdapter wrapper = new PrintDocumentAdapter() {
                    @Override
                    public void onStart() {
                        inner.onStart();
                    }

                    @Override
                    public void onLayout(PrintAttributes oldA, PrintAttributes newA, CancellationSignal cs,
                                         LayoutResultCallback cb, Bundle extras) {
                        inner.onLayout(oldA, newA, cs, cb, extras);
                    }

                    @Override
                    public void onWrite(PageRange[] pages, ParcelFileDescriptor dest, CancellationSignal cs,
                                        WriteResultCallback cb) {
                        inner.onWrite(pages, dest, cs, cb);
                    }

                    @Override
                    public void onFinish() {
                        inner.onFinish();
                        web.evaluateJavascript("window.App && App.afterPrint && App.afterPrint()", null);
                    }
                };
                pm.print("Construction Lab", wrapper,
                        new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
            });
        }

        @JavascriptInterface
        public void changeServer() {
            ui.post(() -> showSetup(null, prefs.getString(KEY_URL, "")));
        }

        @JavascriptInterface
        public String server() {
            return prefs.getString(KEY_URL, "");
        }
    }
}

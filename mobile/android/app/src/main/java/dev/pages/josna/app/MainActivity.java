package dev.pages.josna.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.ContextThemeWrapper;
import android.view.MenuItem;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.LinearLayout;
import android.widget.Toast;
import android.widget.Toolbar;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;

import org.json.JSONException;
import org.json.JSONObject;
import org.json.JSONTokener;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/**
 * একটাই পর্দা: উপরে নাম আর মেনু, নিচে ওয়েবসাইটের খেলার মাঠ আর পাঠ (অ্যাপের ভেতর থেকেই)।
 * পাতার জাভাস্ক্রিপ্টকে অ্যাপের কোনো ক্ষমতা দেওয়া হয় না (addJavascriptInterface নেই)। কোড পড়া-বসানো
 * হয় অ্যাপের দিক থেকে, শুধু অ্যাপের নিজের পাতায়।
 */
public final class MainActivity extends Activity {
    private static final int OPEN = 1;
    private static final int SAVE = 2;
    private static final int CHOOSE = 3;

    private WebView web;
    private SiteServer site;
    private String pendingCode;          // পাতা লোড হলে সম্পাদনার ঘরে বসবে
    private String codeToSave;
    private ValueCallback<Uri[]> chooser;
    private Object backCallback;         // অ্যান্ড্রয়েড ১৩+ এর পিছনে যাওয়ার খবর
    private boolean backRegistered;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        site = new SiteServer(getAssets(), getFilesDir());

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(getColor(R.color.bar));
        Toolbar bar = new Toolbar(new ContextThemeWrapper(this, android.R.style.ThemeOverlay_Material_Dark_ActionBar));
        bar.setTitle(R.string.app_name);
        bar.setTitleTextColor(Color.WHITE);
        bar.inflateMenu(R.menu.main);
        bar.setOnMenuItemClickListener(this::onMenu);
        root.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));
        web = new WebView(this);
        root.addView(web, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        setContentView(root);
        fitSystemBars(root);
        setUpWeb();

        if (state == null) {
            take(getIntent());
        } else {
            // সিস্টেম অ্যাপ বন্ধ করে আবার খুললে লেখা কোডটা ফেরত আসে
            pendingCode = getPreferences(MODE_PRIVATE).getString("code", null);
        }
        web.loadUrl(Links.PLAYGROUND);
    }

    /** অ্যান্ড্রয়েড ১৫+ এ পাতা পুরো পর্দায় আঁকে, তাই পট্টি আর কিবোর্ডের জায়গা নিজে ছাড়তে হয়। */
    private void fitSystemBars(LinearLayout root) {
        if (Build.VERSION.SDK_INT < 30) {
            return;                                 // আগের সংস্করণে adjustResize নিজেই করে
        }
        getWindow().setDecorFitsSystemWindows(false);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            Insets used = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime()
                    | WindowInsets.Type.displayCutout());
            view.setPadding(used.left, used.top, used.right, used.bottom);
            return WindowInsets.CONSUMED;
        });
    }

    private void setUpWeb() {
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return site.serve(request);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return navigate(request);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                pageReady();
                updateBack();
            }

            @Override
            public void doUpdateVisitedHistory(WebView view, String url, boolean isReload) {
                updateBack();
            }

            @Override
            public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                recreate();                          // মেমরি কম পড়লে পুরো অ্যাপ যেন বন্ধ না হয়
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (chooser != null) {
                    chooser.onReceiveValue(null);
                }
                chooser = callback;
                if (start(params.createIntent(), CHOOSE)) {
                    return true;
                }
                chooser = null;
                return false;
            }
        });
    }

    // ───────────── ঠিকানা ─────────────
    /** অ্যাপের পাতা অ্যাপে, ওয়েবসাইটের যা অ্যাপে আছে তাও অ্যাপে, বাকি সব ব্রাউজারে। */
    private boolean navigate(WebResourceRequest request) {
        Uri url = request.getUrl();
        if (!request.isForMainFrame()) {
            return false;
        }
        if (Links.isApp(url.getScheme(), url.getHost())) {
            if (site.exists(url.getPath())) {
                return false;
            }
            // যেমন বই বা ডাউনলোডের পাতা: অ্যাপে নেই, আসল ওয়েবসাইটে খোলা
            openOutside(url.buildUpon().authority(Links.SITE_HOST).build());
        } else if ("https".equals(url.getScheme()) && Links.SITE_HOST.equals(url.getHost()) && site.exists(url.getPath())) {
            web.loadUrl(url.buildUpon().authority(Links.APP_HOST).build().toString());
        } else {
            openOutside(url);
        }
        return true;
    }

    private void openOutside(Uri url) {
        String scheme = url.getScheme();
        if (!("https".equals(scheme) || "http".equals(scheme) || "mailto".equals(scheme) || "tel".equals(scheme))) {
            return;
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, url).addCategory(Intent.CATEGORY_BROWSABLE));
        } catch (ActivityNotFoundException e) {
            say(R.string.no_app);
        }
    }

    private boolean onPlayground() {
        String url = web.getUrl();
        return url != null && (url.startsWith(Links.PLAYGROUND));
    }

    // ───────────── বাইরে থেকে আসা লিংক বা কোড ─────────────
    private void take(Intent intent) {
        String action = intent.getAction();
        String text = null;
        if (Intent.ACTION_VIEW.equals(action) && intent.getData() != null) {
            text = intent.getData().toString();
        } else if (Intent.ACTION_SEND.equals(action)) {
            CharSequence extra = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
            text = extra == null ? null : extra.toString();
        }
        if (text == null) {
            return;
        }
        String payload = Links.payload(text);
        if (payload != null) {
            try {
                pendingCode = Links.decode(payload);
            } catch (IllegalArgumentException e) {
                say(R.string.bad_link);
            }
        } else if (Intent.ACTION_SEND.equals(action) && text.length() <= Links.MAX_CODE) {
            pendingCode = text;
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        take(intent);
        String code = pendingCode;
        pendingCode = null;
        if (code != null) {
            opened(code);          // লেখা কোড থাকলে বদলানোর আগে জিজ্ঞেস করে
        }
    }

    // ───────────── সম্পাদনার ঘর ─────────────
    private void pageReady() {
        if (!onPlayground()) {
            return;
        }
        // ব্যবহারকারী কিছু লিখলে মনে রাখা, যাতে ফাইল খোলার আগে সতর্ক করা যায়
        web.evaluateJavascript("(function(){var e=document.getElementById('code');if(e&&!e.__josna){e.__josna=1;"
                + "e.addEventListener('input',function(){window.__josnaDirty=true})}})()", null);
        if (pendingCode != null) {
            setCode(pendingCode);
            pendingCode = null;
        }
    }

    private void setCode(String code) {
        web.evaluateJavascript("(function(c){var e=document.getElementById('code');if(!e)return;e.value=c;"
                + "e.dispatchEvent(new Event('input',{bubbles:true}));window.__josnaDirty=false})("
                + JSONObject.quote(code) + ")", null);
    }

    private interface Code {
        void use(String code);
    }

    private void readCode(Code then) {
        if (!onPlayground()) {
            say(R.string.need_playground);
            return;
        }
        web.evaluateJavascript("(function(){var e=document.getElementById('code');return e?e.value:null})()", json -> {
            try {
                Object value = new JSONTokener(json).nextValue();
                if (value instanceof String) {
                    then.use((String) value);
                }
            } catch (JSONException e) {
                say(R.string.need_playground);
            }
        });
    }

    // ───────────── মেনু ─────────────
    private boolean onMenu(MenuItem item) {
        int id = item.getItemId();
        if (id == R.id.open) {
            Intent pick = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
            start(pick, OPEN);
        } else if (id == R.id.save) {
            readCode(code -> {
                codeToSave = code;
                start(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                        .setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE, "কোড.jn"), SAVE);
            });
        } else if (id == R.id.share) {
            readCode(this::share);
        } else if (id == R.id.playground) {
            web.loadUrl(Links.PLAYGROUND);
        } else if (id == R.id.learn) {
            web.loadUrl(Links.ORIGIN + "/learn.html");
        } else {
            return false;
        }
        return true;
    }

    private void share(String code) {
        if (Links.looksSecret(code)) {
            say(R.string.has_key);
            return;
        }
        String link = Links.link(code);
        if (link.length() > Links.MAX_LINK) {
            say(R.string.too_long);
            return;
        }
        Intent send = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, link);
        startActivity(Intent.createChooser(send, getString(R.string.share_title)));
    }

    // ───────────── সিস্টেমের ফাইল বাছাই ─────────────
    private boolean start(Intent intent, int request) {
        try {
            startActivityForResult(intent, request);
            return true;
        } catch (ActivityNotFoundException e) {
            say(R.string.no_app);
            return false;
        }
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == CHOOSE) {
            if (chooser != null) {
                chooser.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
                chooser = null;
            }
            return;
        }
        Uri uri = result == RESULT_OK && data != null ? data.getData() : null;
        if (uri == null) {
            return;
        }
        if (request == SAVE && codeToSave != null) {
            write(uri, codeToSave);
        } else if (request == OPEN) {
            read(uri);
        }
    }

    // ড্রাইভের মতো জায়গার ফাইল ধীর হতে পারে, তাই পড়া-লেখা আলাদা থ্রেডে
    private void write(Uri uri, String code) {
        new Thread(() -> {
            boolean done = false;
            try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                if (out != null) {
                    out.write(code.getBytes(StandardCharsets.UTF_8));
                    done = true;
                }
            } catch (IOException | SecurityException e) {
                done = false;
            }
            int message = done ? R.string.saved : R.string.save_failed;
            runOnUiThread(() -> {
                say(message);
                web.evaluateJavascript("window.__josnaDirty=false", null);
            });
        }).start();
    }

    private void read(Uri uri) {
        new Thread(() -> {
            String text = null;
            try (InputStream in = getContentResolver().openInputStream(uri)) {
                if (in != null) {
                    ByteArrayOutputStream out = new ByteArrayOutputStream();
                    byte[] buffer = new byte[8192];
                    for (int n = in.read(buffer); n >= 0 && out.size() <= Links.MAX_CODE; n = in.read(buffer)) {
                        out.write(buffer, 0, n);
                    }
                    if (out.size() <= Links.MAX_CODE) {
                        text = Links.utf8(out.toByteArray());
                    }
                }
            } catch (IOException | SecurityException | IllegalArgumentException e) {
                text = null;
            }
            String code = text;
            runOnUiThread(() -> opened(code));
        }).start();
    }

    private void opened(String code) {
        if (code == null) {
            say(R.string.open_failed);
            return;
        }
        if (!onPlayground()) {
            pendingCode = code;
            web.loadUrl(Links.PLAYGROUND);
            return;
        }
        web.evaluateJavascript("window.__josnaDirty===true", dirty -> {
            if (!"true".equals(dirty)) {
                setCode(code);
                return;
            }
            new AlertDialog.Builder(this)
                    .setMessage(R.string.replace_question)
                    .setPositiveButton(R.string.replace_yes, (dialog, which) -> setCode(code))
                    .setNegativeButton(R.string.cancel, null)
                    .show();
        });
    }

    private void say(int message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }

    // ───────────── পিছনে যাওয়া আর জীবনচক্র ─────────────
    private void updateBack() {
        if (Build.VERSION.SDK_INT < 33) {
            return;
        }
        boolean wanted = web.canGoBack();
        if (wanted == backRegistered) {
            return;
        }
        // পিছনের পাতা না থাকলে নিবন্ধন তুলে নেওয়া হয়, তখন "পিছনে" চাপলে অ্যাপ থেকে বেরোনো যায়
        if (backCallback == null) {
            backCallback = (OnBackInvokedCallback) () -> web.goBack();
        }
        OnBackInvokedDispatcher dispatcher = getOnBackInvokedDispatcher();
        if (wanted) {
            dispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT,
                    (OnBackInvokedCallback) backCallback);
        } else {
            dispatcher.unregisterOnBackInvokedCallback((OnBackInvokedCallback) backCallback);
        }
        backRegistered = wanted;
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {            // অ্যান্ড্রয়েড ১২ আর তার আগে
        if (web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onPause() {
        if (onPlayground() && pendingCode == null) {
            web.evaluateJavascript("(function(){var e=document.getElementById('code');return e?e.value:null})()", json -> {
                try {
                    Object value = new JSONTokener(json).nextValue();
                    if (value instanceof String) {
                        getPreferences(MODE_PRIVATE).edit().putString("code", (String) value).apply();
                    }
                } catch (JSONException e) {
                    // না পেলে আগেরটাই থাকে
                }
            });
        }
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }
}

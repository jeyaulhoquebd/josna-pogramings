package dev.pages.josna.app;

import android.content.res.AssetManager;
import android.net.Uri;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashMap;
import java.util.Map;

/**
 * পাতাগুলো অ্যাপের ভেতর থেকে দেয়, আর পাইথন ইঞ্জিন ও ফন্ট প্রথমবার নামিয়ে ফোনে রেখে দেয়।
 * তাই একবার কোড চালানোর পর ইন্টারনেট ছাড়াও চলে। file:// ব্যবহার করা হয় না।
 */
final class SiteServer {
    private final AssetManager assets;
    private final File cache;

    SiteServer(AssetManager assets, File filesDir) {
        this.assets = assets;
        this.cache = new File(filesDir, "cdn");
    }

    /** পথটির পাতা অ্যাপের ভেতরে আছে কিনা। */
    boolean exists(String path) {
        String name = Links.assetPath(path);
        if (name == null) {
            return false;
        }
        try (InputStream in = assets.open("site/" + name)) {
            return true;
        } catch (IOException e) {
            return false;
        }
    }

    /** null ফেরত দিলে WebView নিজেই ইন্টারনেট থেকে আনে। */
    WebResourceResponse serve(WebResourceRequest request) {
        Uri url = request.getUrl();
        if (Links.isApp(url.getScheme(), url.getHost())) {
            return local(Links.assetPath(url.getPath()));
        }
        if ("GET".equals(request.getMethod()) && Links.isCached(url.getScheme(), url.getHost(), url.getPath())) {
            return cached(url, request.getRequestHeaders());
        }
        return null;
    }

    private WebResourceResponse local(String name) {
        if (name != null) {
            try {
                String type = Links.mimeType(name);
                return response(type, 200, "OK", assets.open("site/" + name), new HashMap<String, String>());
            } catch (IOException e) {
                // নিচে ৪০৪
            }
        }
        return response("text/plain", 404, "Not Found",
                new ByteArrayInputStream("পাওয়া যায়নি".getBytes(StandardCharsets.UTF_8)), new HashMap<String, String>());
    }

    private static WebResourceResponse response(String type, int status, String reason, InputStream body,
            Map<String, String> headers) {
        boolean text = type.startsWith("text/") || type.endsWith("json") || type.endsWith("xml");
        return new WebResourceResponse(type, text ? "utf-8" : null, status, reason, headers, body);
    }

    private WebResourceResponse cached(Uri url, Map<String, String> headers) {
        try {
            File file = new File(cache, name(url.toString()));
            File type = new File(cache, file.getName() + ".type");
            if (!(file.isFile() && type.isFile()) && !download(url.toString(), headers, file, type)) {
                return null;
            }
            byte[] kind = new byte[(int) Math.min(type.length(), 200)];
            try (FileInputStream in = new FileInputStream(type)) {
                int n = in.read(kind);
                if (n <= 0) {
                    return null;
                }
            }
            Map<String, String> reply = new HashMap<>();
            reply.put("Access-Control-Allow-Origin", "*");
            String mime = url.getPath().endsWith(".wasm") ? "application/wasm"
                    : new String(kind, StandardCharsets.UTF_8).split(";")[0].trim();
            return response(mime, 200, "OK", new FileInputStream(file), reply);
        } catch (IOException e) {
            return null;
        }
    }

    private boolean download(String url, Map<String, String> headers, File file, File type) throws IOException {
        if (!cache.isDirectory() && !cache.mkdirs()) {
            return false;
        }
        HttpURLConnection connection = (HttpURLConnection) new URL(url).openConnection();
        File partial = null;
        try {
            connection.setConnectTimeout(15000);
            connection.setReadTimeout(60000);
            // Google Fonts ব্রাউজার দেখে আলাদা CSS দেয়, তাই WebView এর পরিচয়টাই পাঠানো
            for (String header : new String[] {"User-Agent", "Accept"}) {
                String value = headers.get(header);
                if (value != null) {
                    connection.setRequestProperty(header, value);
                }
            }
            if (connection.getResponseCode() != 200) {
                return false;
            }
            partial = File.createTempFile("part", null, cache);
            try (InputStream in = connection.getInputStream(); OutputStream out = new FileOutputStream(partial)) {
                byte[] buffer = new byte[65536];
                for (int n = in.read(buffer); n >= 0; n = in.read(buffer)) {
                    out.write(buffer, 0, n);
                }
            }
            String kind = connection.getContentType();
            try (OutputStream out = new FileOutputStream(type)) {
                out.write((kind == null ? "application/octet-stream" : kind).getBytes(StandardCharsets.UTF_8));
            }
            // পুরোটা নামার পরেই আসল নাম পায়, তাই অর্ধেক ফাইল কখনো ব্যবহার হয় না
            return partial.renameTo(file);
        } finally {
            if (partial != null && partial.exists()) {
                partial.delete();
            }
            connection.disconnect();
        }
    }

    private static String name(String url) {
        try {
            StringBuilder out = new StringBuilder();
            for (byte b : MessageDigest.getInstance("SHA-256").digest(url.getBytes(StandardCharsets.UTF_8))) {
                out.append(Character.forDigit((b >> 4) & 15, 16)).append(Character.forDigit(b & 15, 16));
            }
            return out.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);      // SHA-256 সব ফোনেই আছে
        }
    }
}

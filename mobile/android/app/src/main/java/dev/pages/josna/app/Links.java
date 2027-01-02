package dev.pages.josna.app;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.Inflater;

/**
 * ঠিকানা আর শেয়ার-লিংকের কাজ। অ্যান্ড্রয়েডের কিছু লাগে না, তাই সাধারণ জাভাতেই পরীক্ষা করা যায়।
 * লিংকের বিন্যাস josna/share.py এর সাথে একই: UTF-8 → raw deflate → base64url (= ছাড়া)।
 */
final class Links {
    /** অ্যাপের ভেতরের পাতাগুলোর ঠিকানা। এই নামে ইন্টারনেটে কোনো সার্ভার নেই। */
    static final String APP_HOST = "appassets.androidplatform.net";
    static final String ORIGIN = "https://" + APP_HOST;
    static final String SITE_HOST = "josna.pages.dev";
    static final String SITE = "https://" + SITE_HOST;
    static final String PLAYGROUND = ORIGIN + "/playground.html";
    static final int MAX_CODE = 1024 * 1024;
    static final int MAX_LINK = 60000;

    private static final String ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    private static final Pattern PAYLOAD = Pattern.compile("#jn1=([A-Za-z0-9_-]+)");
    private static final Pattern KEY = Pattern.compile(
            "(?<![A-Za-z0-9_-])(?:sk-[A-Za-z0-9_-]{20,}|(?:gsk_|xai-|csk-)[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,}"
            + "|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16})|-----BEGIN [A-Z ]*PRIVATE KEY-----");

    private Links() {
    }

    static boolean isApp(String scheme, String host) {
        return "https".equals(scheme) && APP_HOST.equals(host);
    }

    /** অ্যাপের ভেতরের ফাইলের নাম; বিপজ্জনক পথ হলে null। */
    static String assetPath(String path) {
        if (path == null || path.indexOf('\\') >= 0 || path.indexOf('\0') >= 0) {
            return null;
        }
        StringBuilder out = new StringBuilder();
        for (String part : path.split("/")) {
            if (part.equals("..")) {
                return null;
            }
            if (!part.isEmpty() && !part.equals(".")) {
                out.append(out.length() > 0 ? "/" : "").append(part);
            }
        }
        if (out.length() == 0 || path.endsWith("/")) {
            out.append(out.length() > 0 ? "/" : "").append("index.html");
        }
        return out.toString();
    }

    static String mimeType(String path) {
        String end = path.substring(path.lastIndexOf('.') + 1).toLowerCase(java.util.Locale.ROOT);
        switch (end) {
            case "html": return "text/html";
            case "js": case "mjs": return "text/javascript";
            case "css": return "text/css";
            case "json": return "application/json";
            case "webmanifest": return "application/manifest+json";
            case "svg": return "image/svg+xml";
            case "png": return "image/png";
            case "jpg": case "jpeg": return "image/jpeg";
            case "ico": return "image/x-icon";
            case "wasm": return "application/wasm";
            case "txt": case "md": return "text/plain";
            default: return "application/octet-stream";
        }
    }

    /** প্রথমবার নামিয়ে ফোনে রেখে দেওয়া হয় এমন জিনিস: পাইথন ইঞ্জিন আর ফন্ট। */
    static boolean isCached(String scheme, String host, String path) {
        if (!"https".equals(scheme) || host == null || path == null) {
            return false;
        }
        if (host.equals("cdn.jsdelivr.net")) {
            return path.startsWith("/npm/pyodide@") || path.startsWith("/pyodide/");
        }
        return host.equals("fonts.googleapis.com") || host.equals("fonts.gstatic.com");
    }

    /** লেখার ভেতরে শেয়ার-লিংক থাকলে তার কোডের অংশ, নাহলে null। */
    static String payload(String text) {
        if (text == null || text.length() > 2 * MAX_CODE) {
            return null;
        }
        Matcher match = PAYLOAD.matcher(text);
        return match.find() ? match.group(1) : null;
    }

    static boolean looksSecret(String code) {
        return KEY.matcher(code).find();
    }

    /** UTF-8 না হলে IllegalArgumentException। শুরুর BOM বাদ যায়। */
    static String utf8(byte[] data) {
        try {
            String text = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(data)).toString();
            return text.startsWith("\uFEFF") ? text.substring(1) : text;
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException("not utf-8", e);
        }
    }

    static String link(String code) {
        Deflater packer = new Deflater(Deflater.BEST_COMPRESSION, true);
        packer.setInput(code.replace("\r\n", "\n").getBytes(StandardCharsets.UTF_8));
        packer.finish();
        ByteArrayOutputStream packed = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        while (!packer.finished()) {
            packed.write(buffer, 0, packer.deflate(buffer));
        }
        packer.end();
        return SITE + "/playground.html#jn1=" + base64(packed.toByteArray());
    }

    static String decode(String payload) {
        if (payload.length() % 4 == 1) {
            throw new IllegalArgumentException("broken link");
        }
        Inflater unpacker = new Inflater(true);
        try {
            // raw deflate পড়তে Inflater শেষে একটা বাড়তি বাইট চায়
            byte[] data = unbase64(payload);
            unpacker.setInput(java.util.Arrays.copyOf(data, data.length + 1));
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            while (!unpacker.finished()) {
                int n = unpacker.inflate(buffer);
                if (n == 0 && (unpacker.needsInput() || unpacker.needsDictionary())) {
                    throw new IllegalArgumentException("broken link");
                }
                out.write(buffer, 0, n);
                if (out.size() > MAX_CODE) {
                    throw new IllegalArgumentException("too large");
                }
            }
            return utf8(out.toByteArray());
        } catch (DataFormatException e) {
            throw new IllegalArgumentException("broken link", e);
        } finally {
            unpacker.end();
        }
    }

    // java.util.Base64 অ্যান্ড্রয়েড ৮ থেকে আছে, আর অ্যাপ ৭ এও চলে, তাই নিজে লেখা
    private static String base64(byte[] data) {
        StringBuilder out = new StringBuilder();
        int bits = 0;
        int count = 0;
        for (byte b : data) {
            bits = (bits << 8) | (b & 0xff);
            count += 8;
            while (count >= 6) {
                count -= 6;
                out.append(ALPHABET.charAt((bits >> count) & 63));
            }
        }
        if (count > 0) {
            out.append(ALPHABET.charAt((bits << (6 - count)) & 63));
        }
        return out.toString();
    }

    private static byte[] unbase64(String text) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        int bits = 0;
        int count = 0;
        for (int i = 0; i < text.length(); i++) {
            int value = ALPHABET.indexOf(text.charAt(i));
            if (value < 0) {
                throw new IllegalArgumentException("broken link");
            }
            bits = (bits << 6) | value;
            count += 6;
            if (count >= 8) {
                count -= 8;
                out.write((bits >> count) & 0xff);
            }
        }
        return out.toByteArray();
    }
}

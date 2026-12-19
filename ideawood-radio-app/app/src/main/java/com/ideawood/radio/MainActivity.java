package com.ideawood.radio;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.WindowManager;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Ideawood Radio: full-screen shell around the radio web player. Audio starts without a tap. */
public class MainActivity extends Activity {
    static final String EXTRA_QUIT = "quit";
    private WebView web;
    private String url;
    private boolean failed;
    private final Handler handler = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (getIntent().getBooleanExtra(EXTRA_QUIT, false)) { quit(); return; }
        url = getString(R.string.radio_url);

        web = new WebView(this);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);   // lets the radio start playing on open
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.setBackgroundColor(0xFF1B120C);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (u.toString().startsWith(url)) return false;
                startActivity(new Intent(Intent.ACTION_VIEW, u));
                return true;
            }
            @Override public void onPageStarted(WebView v, String u, Bitmap f) { failed = false; }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) { failed = true; showOffline(); }
            }
        });
        web.loadUrl(url);

        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
        startForegroundService(new Intent(this, RadioService.class));
    }

    private void showOffline() {
        web.loadDataWithBaseURL(null, "<body style='background:#1b120c;color:#ffb02e;font-family:sans-serif;text-align:center;padding-top:30vh'>"
                + "<h2>IDEAWOOD RADIO</h2><p>No connection. Reconnecting&hellip;</p></body>", "text/html", "utf-8", null);
        handler.postDelayed(() -> { if (web != null) web.loadUrl(url); }, 5000);
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        if (i.getBooleanExtra(EXTRA_QUIT, false)) quit();
    }

    private void quit() {
        stopService(new Intent(this, RadioService.class));
        if (web != null) { web.destroy(); web = null; }
        finishAndRemoveTask();
        android.os.Process.killProcess(android.os.Process.myPid());
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack() && !failed) web.goBack();
        else moveTaskToBack(true);   // keep playing in the background
    }
}

package io.github.mohandakli.coach;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.window.OnBackInvokedDispatcher;

/** L'écran de l'application : la page du coach, la même que sur un ordinateur. */
public final class MainActivity extends Activity {
    private static final int VERSION_MINIMALE = 92;      // du WebView, l'outil d'Android qui affiche la page

    private FrameLayout cadre;
    private Coach coach;        // null tant qu'il démarre
    private WebView page;
    private String vue = "";    // ce que la page montre, par exemple « #partie-123 »
    private boolean visible;

    @Override
    protected void onCreate(Bundle etat) {
        super.onCreate(etat);
        if (etat != null) vue = etat.getString("vue", "");
        cadre = new FrameLayout(this);
        setContentView(cadre);
        if (Build.VERSION.SDK_INT >= 30) cadre.setOnApplyWindowInsetsListener(MainActivity::laisserLesBords);
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::reculer);

        String ancienne = versionTropAncienne();
        if (ancienne != null) {
            proposerLaMiseAJour(ancienne);
            return;
        }
        montrer(new ProgressBar(this));
        Handler principal = new Handler(Looper.getMainLooper());
        Coach.lancer(this).whenComplete((lance, panne) -> principal.post(() -> {
            coach = lance;
            if (panne != null) montrer(texte(getString(R.string.panne, panne.getMessage())));
            else if (page != null) ouvrir();
        }));
        principal.post(this::preparer);      // en même temps que le coach démarre
    }

    /* ---- la page ---- */
    @SuppressLint("SetJavaScriptEnabled")      // la page ne charge que ses propres programmes (voir POLITIQUE dans serveur.py)
    private void preparer() {
        if (isDestroyed() || page != null) return;
        page = new WebView(this);
        page.setBackgroundColor(getColor(R.color.fond));
        page.getSettings().setJavaScriptEnabled(true);
        page.getSettings().setAllowFileAccess(false);
        page.getSettings().setAllowContentAccess(false);
        page.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest demande) {
                Uri lien = demande.getUrl();
                if (lien.toString().startsWith(coach.adresse + "/")) return false;
                if ("https".equals(lien.getScheme())) ouvrirAilleurs(lien);
                return true;
            }

            @Override
            public void doUpdateVisitedHistory(WebView v, String adresse, boolean rechargee) {
                if (adresse.startsWith(coach.adresse + "/")) vue = adresse.substring(coach.adresse.length() + 1);
            }

            @Override
            public void onPageCommitVisible(WebView v, String adresse) {
                if (v == page && v.getParent() == null) montrer(v);
            }

            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail detail) {
                cadre.removeView(v);
                v.destroy();
                if (v == page) page = null;      // Android a repris sa mémoire : on la rouvrira au même endroit
                if (visible) preparer();
                return true;
            }
        });
        if (coach != null) ouvrir();
    }

    private void ouvrir() {
        WebView voulue = page;
        CookieManager.getInstance().setCookie(coach.adresse, "cle=" + coach.cle + "; HttpOnly; SameSite=Strict", posee -> {
            if (voulue == page && voulue != null) voulue.loadUrl(coach.adresse + "/" + vue);
        });
    }

    private void ouvrirAilleurs(Uri lien) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, lien));
        } catch (ActivityNotFoundException e) {
            android.widget.Toast.makeText(this, lien.toString(), android.widget.Toast.LENGTH_LONG).show();
        }
    }

    /** Le geste « retour » : la vue précédente. Depuis la liste des parties, on quitte l'application sans l'arrêter. */
    private void reculer() {
        if (coach == null) finish();
        else if (page == null || vue.isEmpty() || vue.startsWith("#parties")) moveTaskToBack(true);
        else if (page.canGoBack()) page.goBack();
        else page.evaluateJavascript("location.href = '/#parties'", null);      // rouverte sur une partie, sans rien avant
    }

    @Override
    @SuppressLint("GestureBackNavigation")      // avant Android 13 ; ensuite, c'est onCreate qui s'en charge
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        reculer();
    }

    /* ---- pendant une analyse ---- */
    private void suivre(int faites, int restantes) {
        cadre.setKeepScreenOn(restantes == 1);      // une seule partie : tu attends devant l'écran
        String droit = Manifest.permission.POST_NOTIFICATIONS;
        if (Build.VERSION.SDK_INT >= 33 && faites == 0 && restantes > 1 && checkSelfPermission(droit) != PackageManager.PERMISSION_GRANTED
                && !shouldShowRequestPermissionRationale(droit)) requestPermissions(new String[] {droit}, 0);
    }

    @Override
    public void onRequestPermissionsResult(int demande, String[] droits, int[] reponses) {
        Analyses.rafraichir();      // la notification attendait ton accord
    }

    /* ---- la vie de l'écran ---- */
    @Override
    protected void onStart() {
        super.onStart();
        visible = true;
        Analyses.suivre(this, this::suivre);
        if (coach != null) preparer();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (page != null) page.onResume();
    }

    @Override
    protected void onPause() {
        if (page != null) page.onPause();
        super.onPause();
    }

    @Override
    protected void onStop() {
        visible = false;
        Analyses.suivre(this, null);
        super.onStop();
    }

    @Override
    protected void onSaveInstanceState(Bundle etat) {
        super.onSaveInstanceState(etat);
        etat.putString("vue", vue);
    }

    @Override
    protected void onDestroy() {
        cadre.removeAllViews();
        if (page != null) page.destroy();
        page = null;
        super.onDestroy();
    }

    /** Laisse libres la barre d'état, la barre de navigation, l'encoche et le clavier. */
    @SuppressWarnings("NewApi")
    private static WindowInsets laisserLesBords(View v, WindowInsets bords) {
        Insets i = bords.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
        v.setPadding(i.left, i.top, i.right, i.bottom);
        return WindowInsets.CONSUMED;
    }

    /* ---- ce qui s'affiche avant la page ---- */
    private void montrer(View v) {
        cadre.removeAllViews();
        boolean toutLEcran = v == page;
        int taille = toutLEcran ? FrameLayout.LayoutParams.MATCH_PARENT : FrameLayout.LayoutParams.WRAP_CONTENT;
        cadre.addView(v, new FrameLayout.LayoutParams(taille, taille, Gravity.CENTER));
    }

    private TextView texte(String contenu) {
        TextView t = new TextView(this);
        int marge = Math.round(28 * getResources().getDisplayMetrics().density);
        t.setPadding(marge, marge, marge, marge);
        t.setTextSize(17);
        t.setText(contenu);
        return t;
    }

    private static String versionTropAncienne() {
        PackageInfo outil = WebView.getCurrentWebViewPackage();
        if (outil == null || outil.versionName == null) return "?";
        try {
            return Integer.parseInt(outil.versionName.split("\\.")[0]) < VERSION_MINIMALE ? outil.versionName : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private void proposerLaMiseAJour(String ancienne) {
        PackageInfo outil = WebView.getCurrentWebViewPackage();
        Button bouton = new Button(this);
        bouton.setText(R.string.mettre_a_jour);
        bouton.setOnClickListener(v -> ouvrirAilleurs(Uri.parse("https://play.google.com/store/apps/details?id="
                + (outil == null ? "com.google.android.webview" : outil.packageName))));
        LinearLayout colonne = new LinearLayout(this);
        colonne.setOrientation(LinearLayout.VERTICAL);
        colonne.setGravity(Gravity.CENTER_HORIZONTAL);
        colonne.addView(texte(getString(R.string.page_ancienne, ancienne)));
        colonne.addView(bouton, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        montrer(colonne);
    }
}

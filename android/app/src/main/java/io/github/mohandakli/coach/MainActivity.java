package io.github.mohandakli.coach;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.graphics.Insets;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;
import android.window.OnBackInvokedDispatcher;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

/** L'application Android : une fenêtre sur le site du coach, le même partout. Dès la première ouverture, le site reste sur le téléphone et se met à jour seul (web/sw.js). */
public final class MainActivity extends Activity {
    private static final String SITE = "https://mohand-akli.github.io/Personal-Chess-Coach/";
    private static final int VERSION_MINIMALE = 111;      // du WebView, l'outil d'Android qui affiche la page. Il se met à jour dans le Play Store

    private FrameLayout cadre;
    private WebView page;
    private String vue = "";      // ce que la page montre, par exemple « #partie-123 »
    private boolean visible, utilisable, absente;      // absente : la page n'a pas pu s'ouvrir

    @Override
    protected void onCreate(Bundle etat) {
        super.onCreate(etat);
        if (etat != null) vue = etat.getString("vue", "");
        cadre = new FrameLayout(this);
        setContentView(cadre);
        if (Build.VERSION.SDK_INT >= 30) cadre.setOnApplyWindowInsetsListener(MainActivity::laisserLesBords);
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::reculer);
        utilisable = verifierLeWebView();
        new Thread(() -> effacer(new File(getFilesDir(), "chaquopy"))).start();      // le Python des versions 1.0 à 1.2
    }

    /* ---- la page ---- */
    @SuppressLint("SetJavaScriptEnabled")      // seul le site du coach s'ouvre ici, et il ne charge que ses propres programmes
    private void ouvrir() {
        montrer(new ProgressBar(this));
        absente = false;
        if (page == null) {
            page = new WebView(this);
            page.setBackgroundColor(getColor(R.color.fond));
            WebSettings reglages = page.getSettings();
            reglages.setJavaScriptEnabled(true);
            reglages.setDomStorageEnabled(true);
            reglages.setAllowFileAccess(false);
            reglages.setAllowContentAccess(false);
            page.addJavascriptInterface(new Telephone(), "Telephone");
            page.setWebViewClient(new Fenetre());
        }
        page.loadUrl(SITE + vue);
    }

    private final class Fenetre extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest demande) {
            Uri lien = demande.getUrl();
            if (lien.toString().startsWith(SITE)) return false;
            if ("https".equals(lien.getScheme())) ouvrirAilleurs(lien);
            return true;
        }

        @Override
        public void doUpdateVisitedHistory(WebView v, String adresse, boolean rechargee) {
            if (adresse.startsWith(SITE)) vue = adresse.substring(SITE.length());
        }

        @Override
        public void onPageCommitVisible(WebView v, String adresse) {
            if (v == page && !absente && v.getParent() == null) montrer(v);
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest demande, WebResourceError erreur) {
            if (demande.isForMainFrame()) manquer();
        }

        @Override
        public void onReceivedHttpError(WebView v, WebResourceRequest demande, WebResourceResponse reponse) {
            if (demande.isForMainFrame()) manquer();
        }

        @Override
        public void onReceivedSslError(WebView v, SslErrorHandler suite, SslError erreur) {
            suite.cancel();
            manquer();
        }

        @Override
        public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail detail) {
            cadre.removeView(v);
            v.destroy();
            if (v == page) page = null;      // Android a repris sa mémoire : on la rouvrira au même endroit
            if (visible) ouvrir();
            return true;
        }
    }

    /** Seule la première ouverture a besoin d'une connexion : ensuite, le site est sur le téléphone. */
    private void manquer() {
        absente = true;
        proposer(getString(R.string.absente), R.string.reessayer, v -> ouvrir());
    }

    private void ouvrirAilleurs(Uri lien) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, lien));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, lien.toString(), Toast.LENGTH_LONG).show();
        }
    }

    /** Le geste « retour » : la vue précédente. Depuis la liste des parties, on quitte l'application sans l'arrêter. */
    private void reculer() {
        if (page == null || absente || vue.isEmpty() || vue.startsWith("#parties")) moveTaskToBack(true);
        else if (page.canGoBack()) page.goBack();
        else page.evaluateJavascript("location.hash = '#parties'", null);      // rouverte sur une partie, sans rien avant
    }

    @Override
    @SuppressLint("GestureBackNavigation")      // avant Android 13 ; ensuite, c'est onCreate qui s'en charge
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        reculer();
    }

    /** Ce que la page demande au téléphone (web/navigateur.js). */
    public final class Telephone {
        /** Un écran éteint arrête les analyses. */
        @JavascriptInterface
        public void allumer(boolean oui) {
            runOnUiThread(() -> cadre.setKeepScreenOn(oui));
        }

        /** Les données des versions 1.0 à 1.2, qui les gardaient elles-mêmes : {nom: contenu}, ou null s'il n'y en a pas. */
        @JavascriptInterface
        public String anciennes() throws IOException, JSONException {
            Path dossier = new File(getFilesDir(), "donnees").toPath();
            if (!Files.isDirectory(dossier)) return null;
            JSONObject contenus = new JSONObject();
            try (Stream<Path> tout = Files.walk(dossier)) {
                for (Path f : tout.filter(f -> f.toString().endsWith(".json")).collect(Collectors.toList()))
                    contenus.put(dossier.relativize(f).toString(), new String(Files.readAllBytes(f), StandardCharsets.UTF_8));
            }
            return contenus.toString();
        }

        /** La page les a maintenant, et les a retrouvées après une fermeture. */
        @JavascriptInterface
        public void oublier() {
            effacer(new File(getFilesDir(), "donnees"));
        }
    }

    private static void effacer(File dossier) {
        if (!dossier.exists()) return;
        try (Stream<Path> tout = Files.walk(dossier.toPath())) {
            List<Path> duFondVersLeHaut = tout.sorted(Comparator.reverseOrder()).collect(Collectors.toList());
            for (Path f : duFondVersLeHaut) Files.delete(f);
        } catch (IOException e) {
            android.util.Log.w("coach", e);      // ce sera pour la prochaine ouverture
        }
    }

    /* ---- la vie de l'écran ---- */
    @Override
    protected void onStart() {
        super.onStart();
        visible = true;
        if (utilisable && page == null) ouvrir();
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

    /* ---- ce qui s'affiche quand la page ne peut pas ---- */
    private void montrer(View v) {
        cadre.removeAllViews();
        int taille = v == page ? FrameLayout.LayoutParams.MATCH_PARENT : FrameLayout.LayoutParams.WRAP_CONTENT;
        cadre.addView(v, new FrameLayout.LayoutParams(taille, taille, Gravity.CENTER));
    }

    private void proposer(String message, int action, View.OnClickListener suite) {
        int marge = Math.round(28 * getResources().getDisplayMetrics().density);
        TextView texte = new TextView(this);
        texte.setPadding(marge, marge, marge, marge);
        texte.setTextSize(17);
        texte.setText(message);
        Button bouton = new Button(this);
        bouton.setText(action);
        bouton.setOnClickListener(suite);
        LinearLayout colonne = new LinearLayout(this);
        colonne.setOrientation(LinearLayout.VERTICAL);
        colonne.setGravity(Gravity.CENTER_HORIZONTAL);
        colonne.addView(texte);
        colonne.addView(bouton, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        montrer(colonne);
    }

    private boolean verifierLeWebView() {
        PackageInfo outil = WebView.getCurrentWebViewPackage();
        String version = outil == null || outil.versionName == null ? "?" : outil.versionName;
        try {
            if (Integer.parseInt(version.split("\\.")[0]) >= VERSION_MINIMALE) return true;
        } catch (NumberFormatException e) {
            if (outil != null) return true;      // un WebView qui compte autrement : on essaie
        }
        Uri magasin = Uri.parse("https://play.google.com/store/apps/details?id=" + (outil == null ? "com.google.android.webview" : outil.packageName));
        proposer(getString(R.string.page_ancienne, version), R.string.mettre_a_jour, v -> ouvrirAilleurs(magasin));
        return false;
    }
}

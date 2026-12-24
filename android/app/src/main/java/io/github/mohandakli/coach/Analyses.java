package io.github.mohandakli.coach;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.util.Log;

/** Laisse Stockfish finir quand tu quittes l'application ou que l'écran s'éteint. En échange, Android demande une notification. */
public final class Analyses extends Service {
    private static final String CANAL = "analyses", ARRETER = "arreter";
    private static final int EN_COURS = 1, FINIES = 2;
    private static final long DUREE_MAXIMALE = 15 * 60_000;      // d'une seule partie, en millisecondes

    // Tout se passe sur le fil principal : l'ordre des signaux est respecté.
    private static Coach.Signal ecran;      // l'application, quand elle est visible
    private static Analyses service;
    private static int faites, restantes;

    private PowerManager.WakeLock eveil;

    /** Le coach commence une partie, ou les a toutes finies (restantes vaut 0). */
    static void signaler(Context application, int faites, int restantes) {
        new Handler(Looper.getMainLooper()).post(() -> {
            Analyses.faites = faites;
            Analyses.restantes = restantes;
            if (ecran != null) ecran.donner(faites, restantes);
            if (service != null) service.montrer();
            else if (restantes > 0) lancer(application);
        });
    }

    /** L'application devient visible (ecran), ou ne l'est plus (null). */
    static void suivre(Context contexte, Coach.Signal ecran) {
        Analyses.ecran = ecran;
        if (ecran == null) return;
        ecran.donner(faites, restantes);
        contexte.getSystemService(NotificationManager.class).cancel(FINIES);
    }

    static void rafraichir() {
        if (service != null) service.montrer();
    }

    private static void lancer(Context application) {
        try {
            application.startForegroundService(new Intent(application, Analyses.class));
        } catch (IllegalStateException e) {      // tu as déjà quitté l'application : Android peut mettre l'analyse en pause
            Log.w("coach", "Analyse sans notification", e);
        }
    }

    @Override
    public int onStartCommand(Intent demande, int options, int numero) {
        service = this;
        if (restantes > 0 && ARRETER.equals(demande.getAction())) new Thread(Coach::arreterLesAnalyses).start();
        montrer();
        return START_NOT_STICKY;
    }

    /** Met la notification à jour, ou s'arrête quand tout est fini. Android exige startForeground() dans les deux cas. */
    private void montrer() {
        if (Build.VERSION.SDK_INT >= 34) startForeground(EN_COURS, enCours(), ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(EN_COURS, enCours());
        if (restantes > 0) {
            if (eveil == null) {
                eveil = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "coach:analyses");
                eveil.setReferenceCounted(false);
            }
            eveil.acquire(DUREE_MAXIMALE);
            return;
        }
        service = null;
        stopForeground(STOP_FOREGROUND_REMOVE);
        if (ecran == null && faites > 0) getSystemService(NotificationManager.class).notify(FINIES, finies());
        stopSelf();
    }

    @Override
    public void onDestroy() {
        if (eveil != null && eveil.isHeld()) eveil.release();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent demande) {
        return null;
    }

    /* ---- les notifications ---- */
    private Notification enCours() {
        int total = faites + restantes;
        PendingIntent arreter = PendingIntent.getService(this, 0, new Intent(this, Analyses.class).setAction(ARRETER), PendingIntent.FLAG_IMMUTABLE);
        return notification(getString(R.string.analyse_titre))
                .setContentText(total > 1 ? getString(R.string.analyse_plusieurs, Math.min(faites + 1, total), total) : getString(R.string.analyse_une))
                .setProgress(total, faites, total == 1)
                .setOngoing(true)
                .addAction(new Notification.Action.Builder(null, getString(R.string.arreter), arreter).build())
                .build();
    }

    private Notification finies() {
        return notification(getResources().getQuantityString(R.plurals.analyses_finies, faites, faites)).setAutoCancel(true).build();
    }

    private Notification.Builder notification(String titre) {
        NotificationChannel canal = new NotificationChannel(CANAL, getString(R.string.canal), NotificationManager.IMPORTANCE_LOW);
        getSystemService(NotificationManager.class).createNotificationChannel(canal);
        Intent application = new Intent(this, MainActivity.class).setAction(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        return new Notification.Builder(this, CANAL)
                .setSmallIcon(R.drawable.cavalier_notification)
                .setColor(getColor(R.color.vert))
                .setContentTitle(titre)
                .setContentIntent(PendingIntent.getActivity(this, 0, application, PendingIntent.FLAG_IMMUTABLE));
    }
}

package io.github.mohandakli.coach;

import android.content.Context;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.File;
import java.util.List;
import java.util.concurrent.CompletableFuture;

/** Le coach : Python, son petit serveur et Stockfish. Il démarre une seule fois, et vit aussi longtemps que l'application. */
final class Coach {
    /** Python l'appelle à chaque partie commencée, et à la fin des analyses. */
    interface Signal {
        void donner(int faites, int restantes);
    }

    private static CompletableFuture<Coach> unique;

    final String adresse;
    final String cle;      // la page doit la présenter : les autres applications du téléphone voient aussi ce port

    static synchronized CompletableFuture<Coach> lancer(Context contexte) {
        if (unique == null || unique.isCompletedExceptionally()) {
            Context application = contexte.getApplicationContext();
            unique = CompletableFuture.supplyAsync(() -> new Coach(application), tache -> new Thread(tache, "coach").start());
        }
        return unique;
    }

    private Coach(Context application) {
        if (!Python.isStarted()) Python.start(new AndroidPlatform(application));
        String donnees = new File(application.getFilesDir(), "donnees").getPath();
        String stockfish = new File(application.getApplicationInfo().nativeLibraryDir, "libstockfish.so").getPath();
        Signal signal = (faites, restantes) -> Analyses.signaler(application, faites, restantes);
        List<PyObject> reponse = python().callAttr("demarrer", donnees, stockfish, signal).asList();
        adresse = "http://127.0.0.1:" + reponse.get(0).toInt();
        cle = reponse.get(1).toString();
    }

    static void arreterLesAnalyses() {
        python().callAttr("arreter");
    }

    private static PyObject python() {
        return Python.getInstance().getModule("src.telephone");
    }
}

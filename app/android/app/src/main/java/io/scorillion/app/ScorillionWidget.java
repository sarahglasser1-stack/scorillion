package io.scorillion.app;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.view.View;
import android.widget.RemoteViews;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.temporal.ChronoUnit;

/**
 * "play scorillion" home screen widget.
 * Before you play: goat + PLAY SCORILLION + "game #N is live". After: your score + countdown to the next game (midnight ET).
 */
public class ScorillionWidget extends AppWidgetProvider {
    static final String PREFS = "scorillion_widget";
    private static final ZoneId ET = ZoneId.of("America/New_York");
    private static final LocalDate LAUNCH = LocalDate.of(2026, 12, 4); // game #1

    static void refresh(Context ctx) {
        AppWidgetManager m = AppWidgetManager.getInstance(ctx);
        int[] ids = m.getAppWidgetIds(new ComponentName(ctx, ScorillionWidget.class));
        if (ids.length > 0) new ScorillionWidget().onUpdate(ctx, m, ids);
    }

    @Override
    public void onUpdate(Context ctx, AppWidgetManager m, int[] ids) {
        ZonedDateTime now = ZonedDateTime.now(ET);
        LocalDate today = now.toLocalDate();
        long game = ChronoUnit.DAYS.between(LAUNCH, today) + 1;
        ZonedDateTime midnight = today.plusDays(1).atStartOfDay(ET);
        long msLeft = midnight.toInstant().toEpochMilli() - System.currentTimeMillis();

        SharedPreferences p = ctx.getSharedPreferences(PREFS, 0);
        int score = p.getInt("score", -1);
        boolean played = today.toString().equals(p.getString("day", "")) && score >= 0;

        RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_scorillion);
        v.setViewVisibility(R.id.w_before, played ? View.GONE : View.VISIBLE);
        v.setViewVisibility(R.id.w_after, played ? View.VISIBLE : View.GONE);
        v.setTextViewText(R.id.w_live, "game #" + game + " is live");
        if (played) {
            v.setTextViewText(R.id.w_score, String.valueOf(score));
            v.setTextViewText(R.id.w_played, "you played #" + game);
            v.setChronometer(R.id.w_next, SystemClock.elapsedRealtime() + msLeft, "next in %s", true);
            v.setChronometerCountDown(R.id.w_next, true);
        } else {
            v.setChronometer(R.id.w_next, SystemClock.elapsedRealtime(), null, false);
        }
        Intent open = new Intent(ctx, MainActivity.class);
        v.setOnClickPendingIntent(R.id.w_root, PendingIntent.getActivity(ctx, 0, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
        for (int id : ids) m.updateAppWidget(id, v);

        // wake up just after midnight ET so the new game shows (inexact alarm, no extra permission)
        Intent tick = new Intent(ctx, ScorillionWidget.class).setAction(AppWidgetManager.ACTION_APPWIDGET_UPDATE)
            .putExtra(AppWidgetManager.EXTRA_APPWIDGET_IDS, ids);
        PendingIntent pi = PendingIntent.getBroadcast(ctx, 1, tick, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
        if (am != null) am.set(AlarmManager.RTC, midnight.toInstant().toEpochMilli() + 60_000, pi);
    }
}

package io.scorillion.app;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Hands today's date + score from the game to the home screen widget (ScorillionWidget). */
@CapacitorPlugin(name = "ScorillionWidget")
public class WidgetPlugin extends Plugin {
    @PluginMethod
    public void update(PluginCall call) {
        getContext().getSharedPreferences(ScorillionWidget.PREFS, 0).edit()
            .putString("day", call.getString("day", ""))
            .putInt("score", call.getInt("score", -1))
            .apply();
        ScorillionWidget.refresh(getContext());
        call.resolve(new JSObject());
    }
}

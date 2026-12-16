package io.scorillion.app;

import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(WidgetPlugin.class); // feeds the "play scorillion" home screen widget
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
    }
}

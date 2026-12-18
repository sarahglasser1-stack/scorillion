import Capacitor
import WidgetKit

// Hands today's date + score from the game to the home screen widget (ScorillionWidget) through the shared App Group.
@objc(WidgetPlugin)
public class WidgetPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "WidgetPlugin"
    public let jsName = "ScorillionWidget"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "update", returnType: CAPPluginReturnPromise)
    ]

    @objc func update(_ call: CAPPluginCall) {
        let shared = UserDefaults(suiteName: "group.io.scorillion.app")
        shared?.set(call.getString("day") ?? "", forKey: "day")
        shared?.set(call.getInt("score") ?? -1, forKey: "score")
        shared?.set(call.getInt("streak") ?? 0, forKey: "streak")
        WidgetCenter.shared.reloadAllTimelines()
        call.resolve()
    }
}

// Capacitor's view controller, plus our own plugin.
class ScorillionViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(WidgetPlugin())
    }
}

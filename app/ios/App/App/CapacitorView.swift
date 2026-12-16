import SwiftUI
import Capacitor

struct CapacitorView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> ScorillionViewController {
        ScorillionViewController()
    }

    func updateUIViewController(_ vc: ScorillionViewController, context: Context) {}
}

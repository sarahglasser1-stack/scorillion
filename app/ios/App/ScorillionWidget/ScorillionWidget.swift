import WidgetKit
import SwiftUI

// "play scorillion" home screen widget.
// Before you play: goat + PLAY SCORILLION + "game #N is live". After: your score + countdown to the next game (midnight ET).
// The game writes today's date + score into the App Group (WidgetPlugin.swift); the widget works out the game # itself.

private let et = TimeZone(identifier: "America/New_York")!
private var etCal: Calendar { var c = Calendar(identifier: .gregorian); c.timeZone = et; return c }
private let launch = DateComponents(year: 2026, month: 12, day: 4) // game #1

private func etDay(_ d: Date) -> String {
    let f = DateFormatter(); f.calendar = etCal; f.timeZone = et; f.locale = Locale(identifier: "en_US_POSIX")
    f.dateFormat = "yyyy-MM-dd"; return f.string(from: d)
}
private func gameNumber(_ d: Date) -> Int {
    let start = etCal.date(from: launch)!
    let today = etCal.startOfDay(for: d)
    return (etCal.dateComponents([.day], from: start, to: today).day ?? 0) + 1
}
private func nextMidnightET(_ d: Date) -> Date {
    etCal.date(byAdding: .day, value: 1, to: etCal.startOfDay(for: d))!
}

struct Entry: TimelineEntry {
    let date: Date
    let game: Int
    let score: Int? // nil = not played yet
    let next: Date
}

struct Provider: TimelineProvider {
    func read(_ now: Date) -> Entry {
        let shared = UserDefaults(suiteName: "group.io.scorillion.app")
        let day = shared?.string(forKey: "day") ?? ""
        let s = shared?.object(forKey: "score") as? Int ?? -1
        let played = day == etDay(now) && s >= 0
        return Entry(date: now, game: gameNumber(now), score: played ? s : nil, next: nextMidnightET(now))
    }
    func placeholder(in context: Context) -> Entry { Entry(date: Date(), game: gameNumber(Date()), score: nil, next: nextMidnightET(Date())) }
    func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) { completion(read(Date())) }
    func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        let now = Date(), mid = nextMidnightET(now)
        // flip back to "play" for the new game right at midnight ET
        let fresh = Entry(date: mid, game: gameNumber(mid.addingTimeInterval(60)), score: nil, next: nextMidnightET(mid.addingTimeInterval(60)))
        completion(Timeline(entries: [read(now), fresh], policy: .after(mid.addingTimeInterval(60))))
    }
}

private let navy = Color(red: 6/255, green: 10/255, blue: 22/255)
private let amber = Color(red: 1, green: 200/255, blue: 58/255)
private let turf = Color(red: 79/255, green: 211/255, blue: 106/255)
private let dim = Color(red: 141/255, green: 151/255, blue: 181/255)
private let chalk = Color(red: 242/255, green: 238/255, blue: 223/255)

struct WidgetView: View {
    let e: Entry
    var body: some View {
        VStack(spacing: 0) {
            if let s = e.score {
                Text("🐐").font(.system(size: 30))
                Text("\(s)").font(.custom("PressStart2P-Regular", size: 22)).foregroundColor(turf).padding(.top, 10)
                    .minimumScaleFactor(0.6).lineLimit(1)
                Text("you played #\(e.game)").font(.custom("VT323-Regular", size: 18)).foregroundColor(dim).padding(.top, 6)
                HStack(spacing: 4) {
                    Text("next in").font(.custom("VT323-Regular", size: 18)).foregroundColor(chalk)
                    Text(e.next, style: .timer).font(.custom("VT323-Regular", size: 18)).foregroundColor(chalk)
                        .monospacedDigit().fixedSize()
                }
            } else {
                Text("🐐").font(.system(size: 52))
                Text("PLAY\nSCORILLION").font(.custom("PressStart2P-Regular", size: 11)).foregroundColor(amber)
                    .multilineTextAlignment(.center).lineSpacing(5).padding(.top, 10)
                Text("game #\(e.game) is live").font(.custom("VT323-Regular", size: 18)).foregroundColor(dim).padding(.top, 4)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

@main
struct ScorillionWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "ScorillionWidget", provider: Provider()) { e in
            if #available(iOS 17.0, *) {
                WidgetView(e: e).containerBackground(navy, for: .widget)
            } else {
                WidgetView(e: e).background(navy)
            }
        }
        .configurationDisplayName("play scorillion")
        .description("today's game, or your score once you've played.")
        .supportedFamilies([.systemSmall])
    }
}

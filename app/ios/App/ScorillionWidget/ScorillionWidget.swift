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
    let streak: Int
}

struct Provider: TimelineProvider {
    func read(_ now: Date) -> Entry {
        let shared = UserDefaults(suiteName: "group.io.scorillion.app")
        let day = shared?.string(forKey: "day") ?? ""
        let s = shared?.object(forKey: "score") as? Int ?? -1
        let played = day == etDay(now) && s >= 0
        // streak only survives if you played today or yesterday (ET)
        let yday = etDay(now.addingTimeInterval(-86400))
        let st = (day == etDay(now) || day == yday) ? (shared?.integer(forKey: "streak") ?? 0) : 0
        return Entry(date: now, game: gameNumber(now), score: played ? s : nil, next: nextMidnightET(now), streak: st)
    }
    func placeholder(in context: Context) -> Entry { Entry(date: Date(), game: gameNumber(Date()), score: nil, next: nextMidnightET(Date()), streak: 3) }
    func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) { completion(read(Date())) }
    func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        let now = Date(), mid = nextMidnightET(now)
        // flip back to "play" for the new game right at midnight ET
        let cur = read(now)
        let fresh = Entry(date: mid, game: gameNumber(mid.addingTimeInterval(60)), score: nil, next: nextMidnightET(mid.addingTimeInterval(60)), streak: cur.score != nil ? cur.streak : 0)
        completion(Timeline(entries: [cur, fresh], policy: .after(mid.addingTimeInterval(60))))
    }
}

// Sarah, Dec 18: widget = streak + game #. Lighter navy than before so it never reads as a black square.
private let navyTop = Color(red: 26/255, green: 36/255, blue: 72/255)
private let navyBot = Color(red: 12/255, green: 18/255, blue: 40/255)
private let amber = Color(red: 1, green: 200/255, blue: 58/255)
private let turf = Color(red: 79/255, green: 211/255, blue: 106/255)
private let dim = Color(red: 160/255, green: 170/255, blue: 200/255)
private let chalk = Color(red: 242/255, green: 238/255, blue: 223/255)
private let bg = LinearGradient(colors: [navyTop, navyBot], startPoint: .top, endPoint: .bottom)

struct WidgetView: View {
    let e: Entry
    var body: some View {
        VStack(spacing: 0) {
            Text("SCORILLION").font(.custom("PressStart2P-Regular", size: 8)).foregroundColor(amber)
            Spacer(minLength: 4)
            HStack(alignment: .firstTextBaseline, spacing: 4) {
                Text("🔥").font(.system(size: 24))
                Text("\(e.streak)").font(.custom("PressStart2P-Regular", size: 26)).foregroundColor(chalk)
                    .minimumScaleFactor(0.5).lineLimit(1)
            }
            Text("day streak").font(.custom("VT323-Regular", size: 17)).foregroundColor(dim)
            Spacer(minLength: 4)
            if let s = e.score {
                Text("#\(e.game) · \(s) pts").font(.custom("VT323-Regular", size: 19)).foregroundColor(turf)
                    .lineLimit(1).minimumScaleFactor(0.7)
            } else {
                Text("▲ PLAY #\(e.game)").font(.custom("PressStart2P-Regular", size: 9)).foregroundColor(amber)
                    .lineLimit(1).minimumScaleFactor(0.7)
            }
        }
        .padding(.vertical, 2)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

@main
struct ScorillionWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "ScorillionWidget", provider: Provider()) { e in
            if #available(iOS 17.0, *) {
                WidgetView(e: e).containerBackground(for: .widget) { bg }
            } else {
                WidgetView(e: e).padding().background(bg)
            }
        }
        .configurationDisplayName("play scorillion")
        .description("your streak and today's game #.")
        .supportedFamilies([.systemSmall])
    }
}

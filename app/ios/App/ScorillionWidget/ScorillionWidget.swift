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
        let cur = read(now)
        var entries = [cur]
        // one entry per hour until midnight ET so the "play today" line rotates
        var t = Date(timeIntervalSince1970: (floor(now.timeIntervalSince1970 / 3600) + 1) * 3600) // top of the next hour
        while t < mid {
            entries.append(Entry(date: t, game: cur.game, score: cur.score, next: cur.next, streak: cur.streak))
            t = t.addingTimeInterval(3600)
        }
        // flip back to "play" for the new game right at midnight ET (a streak survives only if you played today)
        entries.append(Entry(date: mid, game: gameNumber(mid.addingTimeInterval(60)), score: nil, next: nextMidnightET(mid.addingTimeInterval(60)), streak: cur.score != nil ? cur.streak : 0))
        completion(Timeline(entries: entries, policy: .after(mid.addingTimeInterval(60))))
    }
}

// Sarah, Dec 18: widget = streak + game #, with a line that changes through the day.
// Not played yet: rotates through PLAY_LINES every hour. Played: your score, then a countdown to the next game.
private let PLAY_LINES = [
    "keep the streak alive",
    "today's scorillion is live",
    "how well do you know ball?",
    "find the sleeper 👀",
]
private let FIRST_LINES = [ // no streak yet
    "today's game is live",
    "how well do you know ball?",
    "7 questions. 25 seconds.",
    "find the sleeper 👀",
]

private let navyTop = Color(red: 20/255, green: 30/255, blue: 64/255)
private let navyBot = Color(red: 8/255, green: 13/255, blue: 31/255)
private let amber = Color(red: 1, green: 200/255, blue: 58/255)
private let turf = Color(red: 79/255, green: 211/255, blue: 106/255)
private let dim = Color(red: 150/255, green: 160/255, blue: 192/255)
private let chalk = Color(red: 242/255, green: 238/255, blue: 223/255)
private let bg = LinearGradient(colors: [navyTop, navyBot], startPoint: .top, endPoint: .bottom)

struct WidgetView: View {
    let e: Entry
    @Environment(\.widgetFamily) private var family
    private var line: String {
        let h = etCal.component(.hour, from: e.date)
        let lines = e.streak > 0 ? PLAY_LINES : FIRST_LINES
        return lines[h % lines.count]
    }
    // flame and number share one line, nudged so the flame sits level with the digits
    private func streakNumber(_ size: CGFloat) -> some View {
        (Text("🔥").font(.system(size: size * 0.85)).baselineOffset(size * 0.12)
         + Text(" \(e.streak)").font(.custom("PressStart2P-Regular", size: size)).foregroundColor(chalk))
            .lineLimit(1).minimumScaleFactor(0.5)
    }
    private var message: some View {
        Group {
            if let s = e.score {
                VStack(spacing: 1) {
                    Text("#\(e.game) · \(s) pts").foregroundColor(turf)
                    HStack(spacing: 4) {
                        Text("next in").foregroundColor(dim)
                        Text(e.next, style: .timer).foregroundColor(dim).monospacedDigit().fixedSize()
                    }
                }
            } else {
                VStack(spacing: 1) {
                    Text(line).foregroundColor(chalk).lineLimit(2)
                    Text("▲ play #\(e.game) 🐐").foregroundColor(amber).lineLimit(1)
                }
            }
        }
        .minimumScaleFactor(0.75).multilineTextAlignment(.center)
    }
    var body: some View {
        if family == .systemMedium {
            // rectangle: streak on the left, today's line on the right
            HStack(spacing: 12) {
                VStack(spacing: 6) {
                    Text("SCORILLION").font(.custom("PressStart2P-Regular", size: 8)).foregroundColor(amber).kerning(0.5)
                    streakNumber(30)
                    Text("DAY STREAK").font(.custom("PressStart2P-Regular", size: 7)).foregroundColor(dim).kerning(1)
                }
                .frame(maxWidth: .infinity)
                Rectangle().fill(Color.white.opacity(0.10)).frame(width: 1).padding(.vertical, 10)
                message.font(.custom("VT323-Regular", size: 21))
                    .frame(maxWidth: .infinity)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            VStack(spacing: 0) {
                Text("SCORILLION").font(.custom("PressStart2P-Regular", size: 8)).foregroundColor(amber).kerning(0.5)
                Spacer(minLength: 2)
                streakNumber(26)
                Text("DAY STREAK").font(.custom("PressStart2P-Regular", size: 7)).foregroundColor(dim).kerning(1).padding(.top, 6)
                Spacer(minLength: 2)
                Rectangle().fill(Color.white.opacity(0.10)).frame(height: 1).padding(.horizontal, 6)
                message.font(.custom("VT323-Regular", size: 16)).padding(.top, 5)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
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
        .supportedFamilies([.systemSmall, .systemMedium])
    }
}

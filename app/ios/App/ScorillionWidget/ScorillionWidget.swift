import WidgetKit
import SwiftUI

// Scorillion home screen widgets (Jumbotron, Down marker, Classic).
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

// Sarah, Dec 18: three widget styles people pick from in the widget gallery, each small (square) + medium (rectangle):
//   Jumbotron (hangs over a hardwood court), Down marker (black board on turf), Classic (plain Scorillion navy).
// Before you play: a line that rotates every hour + PLAY #N. After: today's points. No live countdown
// (Text(.timer) rendered the whole widget black on device).
private let PLAY_LINES = [
    "keep it alive",
    "it's game time",
    "know ball?",
    "find the sleeper",
]
private let FIRST_LINES = [ // no streak yet
    "it's game time",
    "know ball?",
    "7 questions. go.",
    "find the sleeper",
]

private func rgb(_ r: Double, _ g: Double, _ b: Double) -> Color { Color(red: r/255, green: g/255, blue: b/255) }
private let amber = rgb(255, 200, 58)
private let amberDeep = rgb(106, 74, 7)
private let turfGreen = rgb(79, 211, 106)
private let chalk = rgb(242, 238, 223)
private let dim = rgb(141, 151, 181)
private let ink = rgb(3, 5, 12)
private let navy = rgb(6, 10, 22)
private let sky = rgb(22, 34, 74)
private let steel = rgb(27, 36, 64)
private let px = "PressStart2P-Regular"
private let vt = "VT323-Regular"

enum Style { case jumbotron, downs, classic }

private func rotatingLine(_ e: Entry) -> String {
    let h = etCal.component(.hour, from: e.date)
    let lines = e.streak > 0 ? PLAY_LINES : FIRST_LINES
    return lines[h % lines.count]
}

// STANDARD (Sarah, Dec 18): 🔥 and the number sit side by side, bottoms level, and the pair is centered in its box.
// The flame is lifted with .offset (draws higher without changing the layout), so the pair's box stays the
// number's own box and centers cleanly. Never use baselineOffset here: it adds space above and pushes the pair up.
private func streakView(_ n: Int, size: CGFloat, color: Color) -> some View {
    HStack(alignment: .lastTextBaseline, spacing: size * 0.1) {
        Text("🔥").font(.system(size: size * 0.87)).offset(y: -size * 0.28)
        Text("\(n)").font(.custom(px, size: size)).foregroundColor(color)
    }
    .lineLimit(1).minimumScaleFactor(0.6)
}
private func pointsView(_ n: Int, size: CGFloat, color: Color, unit: Color) -> some View {
    HStack(alignment: .lastTextBaseline, spacing: 5) {
        Text("\(n)").font(.custom(px, size: size)).foregroundColor(color)
        Text("PTS").font(.custom(px, size: 8)).foregroundColor(unit)
    }
    .lineLimit(1).minimumScaleFactor(0.6)
}

// trapezoid for the jumbotron's top cap (narrow top) and underside (narrow bottom)
struct Trapezoid: Shape {
    var narrowTop: Bool
    var inset: CGFloat = 0.08
    func path(in r: CGRect) -> Path {
        var p = Path(); let d = r.width * inset
        if narrowTop {
            p.move(to: CGPoint(x: r.minX + d, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX - d, y: r.minY))
            p.addLine(to: CGPoint(x: r.maxX, y: r.maxY)); p.addLine(to: CGPoint(x: r.minX, y: r.maxY))
        } else {
            p.move(to: CGPoint(x: r.minX, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX, y: r.minY))
            p.addLine(to: CGPoint(x: r.maxX - d, y: r.maxY)); p.addLine(to: CGPoint(x: r.minX + d, y: r.maxY))
        }
        p.closeSubpath(); return p
    }
}

struct Background: View {
    let style: Style
    var body: some View {
        switch style {
        case .jumbotron: // faded hardwood
            LinearGradient(colors: [rgb(220, 174, 116), rgb(207, 154, 92)], startPoint: .top, endPoint: .bottom)
                .overlay(LinearGradient(colors: [Color.white.opacity(0.10), .clear], startPoint: .topLeading, endPoint: .center))
        case .downs: // turf with soft mowing stripes and two yard lines
            ZStack {
                LinearGradient(colors: [rgb(47, 138, 62), rgb(37, 115, 58)], startPoint: .top, endPoint: .bottom)
                HStack(spacing: 0) {
                    ForEach(0..<8, id: \.self) { i in
                        Rectangle().fill(i % 2 == 0 ? Color.white.opacity(0.05) : Color.black.opacity(0.05))
                    }
                }
                GeometryReader { g in
                    Rectangle().fill(Color.white.opacity(0.45)).frame(width: 3).position(x: g.size.width * 0.105, y: g.size.height / 2)
                    Rectangle().fill(Color.white.opacity(0.45)).frame(width: 3).position(x: g.size.width * 0.895, y: g.size.height / 2)
                }
            }
        case .classic:
            RadialGradient(colors: [sky, navy], center: .top, startRadius: 0, endRadius: 220)
        }
    }
}

struct WidgetView: View {
    let e: Entry
    let style: Style
    @Environment(\.widgetFamily) private var family
    private var wide: Bool { family == .systemMedium }

    // what goes on the board / screen
    private var boardContent: some View {
        // both halves share one baseline so 🔥 1 and 195 line up; each half is centered in its own side
        HStack(alignment: .lastTextBaseline, spacing: 0) {
            streakView(e.streak, size: 23, color: style == .downs ? .white : amber)
                .frame(maxWidth: .infinity)
            if wide {
                Group {
                    if let s = e.score {
                        pointsView(s, size: 23, color: style == .downs ? amber : turfGreen, unit: style == .downs ? rgb(207, 211, 220) : dim)
                    } else {
                        Text("GAME #\(e.game)").font(.custom(px, size: 11)).foregroundColor(chalk).lineLimit(1)
                    }
                }
                .frame(maxWidth: .infinity)
            }
        }
        // the emoji carries extra invisible space below it, which made the pair sit high.
        // Measured on device (Dec 18): 28px above vs 51px below at 3x → move down 3.8pt (0.167 × the 23pt number).
        .offset(y: 23 * 0.167)
    }
    private var divider: some View {
        Rectangle().fill(style == .downs ? rgb(43, 45, 51) : steel).frame(width: 2, height: 28).opacity(wide ? 1 : 0)
    }

    // the line(s) under the board
    private var caption: some View {
        VStack(spacing: 5) {
            if let s = e.score {
                Text(wide ? "NEXT GAME 12 AM ET" : "\(s) PTS TODAY")
                    .font(.custom(px, size: 7)).foregroundColor(wide ? dim : turfGreen)
            } else {
                Text(rotatingLine(e)).font(.custom(vt, size: 16)).foregroundColor(chalk)
                if wide {
                    Text("▲ PLAY #\(e.game)").font(.custom(px, size: 7)).foregroundColor(amber)
                }
            }
        }
        .lineLimit(1).minimumScaleFactor(0.7)
        .padding(.horizontal, style == .classic ? 0 : 9).padding(.vertical, style == .classic ? 0 : 6)
        .background(style == .classic ? Color.clear : navy.opacity(0.88))
        .clipShape(RoundedRectangle(cornerRadius: 8))
    }

    private var board: some View {
        let w: CGFloat = wide ? 236 : 116
        return Group {
            switch style {
            case .jumbotron:
                VStack(spacing: 0) {
                    // one center mast running up out of the widget
                    Rectangle().fill(rgb(58, 74, 122)).frame(width: 4, height: 0)
                        .overlay(alignment: .bottom) { Rectangle().fill(rgb(58, 74, 122)).frame(width: 4, height: 120) }
                    Rectangle().fill(rgb(42, 55, 96)).frame(width: 18, height: 5)
                    Trapezoid(narrowTop: true).fill(LinearGradient(colors: [rgb(74, 90, 140), rgb(42, 55, 96)], startPoint: .top, endPoint: .bottom))
                        .frame(width: w, height: 16)
                        .overlay(Text("SCORILLION").font(.custom(px, size: 7)).foregroundColor(amber).padding(.top, 2))
                    boardContent
                        .frame(width: w - 10, height: 44)
                        .background(rgb(2, 4, 10))
                        .overlay(divider)
                        .padding(5)
                        .background(rgb(35, 47, 85))
                    Trapezoid(narrowTop: false).fill(LinearGradient(colors: [rgb(20, 28, 54), rgb(11, 17, 36)], startPoint: .top, endPoint: .bottom))
                        .frame(width: w, height: 10)
                }
                .shadow(color: rgb(50, 25, 0).opacity(0.35), radius: 4, y: 6)
            case .downs:
                VStack(spacing: 4) {
                    Text("SCORILLION").font(.custom(px, size: 6)).foregroundColor(.white)
                    boardContent
                        .frame(width: wide ? 280 : 122, height: 52)
                        .background(rgb(10, 11, 13))
                        .overlay(divider)
                        .clipShape(RoundedRectangle(cornerRadius: 4))
                        .overlay(RoundedRectangle(cornerRadius: 4).stroke(chalk, lineWidth: 3))
                }
                .shadow(color: Color.black.opacity(0.35), radius: 4, y: 5)
            case .classic:
                VStack(spacing: 12) {
                    Text("SCORILLION").font(.custom(px, size: 7)).foregroundColor(amber)
                    boardContent.frame(width: wide ? 290 : 126, height: 36).overlay(divider)
                }
            }
        }
    }

    var body: some View {
        VStack(spacing: style == .classic ? 12 : 12) {
            board
            caption
        }
        // measured on device: the stack sat 5px (1.7pt at 3x) closer to the top than the bottom; split it evenly
        .offset(y: 0.8)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .widgetURL(URL(string: "scorillion://play")) // tap → straight into today's game
    }
}

// jumbotron-style frame around every widget: steel ring + a thin dark-amber line inside it
private struct Frame: View {
    var body: some View {
        ZStack {
            ContainerRelativeShape().strokeBorder(steel, lineWidth: 4)
            ContainerRelativeShape().inset(by: 4).strokeBorder(amberDeep, lineWidth: 2)
        }
    }
}

private func styled(_ e: Entry, _ style: Style) -> some View {
    Group {
        if #available(iOS 17.0, *) {
            WidgetView(e: e, style: style)
                .containerBackground(for: .widget) { Background(style: style).overlay(Frame()) }
        } else {
            WidgetView(e: e, style: style).background(Background(style: style).overlay(Frame()))
        }
    }
}

struct JumbotronWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "ScorillionJumbotron", provider: Provider()) { e in styled(e, .jumbotron) }
            .configurationDisplayName("Jumbotron")
            .description("your streak on the big screen, over the court.")
            .supportedFamilies([.systemSmall, .systemMedium])
    }
}
struct DownsWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "ScorillionDowns", provider: Provider()) { e in styled(e, .downs) }
            .configurationDisplayName("Down marker")
            .description("your streak on the sideline board.")
            .supportedFamilies([.systemSmall, .systemMedium])
    }
}
struct ClassicWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "ScorillionWidget", provider: Provider()) { e in styled(e, .classic) }
            .configurationDisplayName("Classic")
            .description("your streak in Scorillion navy.")
            .supportedFamilies([.systemSmall, .systemMedium])
    }
}

@main
struct ScorillionWidgets: WidgetBundle {
    var body: some Widget {
        JumbotronWidget()
        DownsWidget()
        ClassicWidget()
    }
}

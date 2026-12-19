import AppKit
import FreefallCore
import SwiftUI
import Testing
@testable import FreefallApp

/// `OBSegments` packs its pills with a wrapping `Layout` (OBFlow) rather than an
/// `HStack`, because the provider list grows with the brain's vendor table
/// (#759). Eleven names are wider than the onboarding column, and an `HStack`
/// answers that by squeezing each name onto several wrapped lines: the row grows
/// to an arbitrary height and the pills stop looking like pills. Measured on
/// this Mac, 11 names at 480pt are 64pt with OBFlow and 90pt with an `HStack`.
///
/// The difference is exact, not approximate: a wrapped row is always a whole
/// number of full-height pills plus the gaps, so the height can never land
/// between rows the way a squeezed single row does.
@MainActor
func pillRow(_ names: [String], width: CGFloat?) -> (w: Int, h: Int) {
    _ = NSApplication.shared
    let pills = OBSegments(label: "Provider", options: names.map { (value: $0, title: $0) },
                           selection: .constant(names[0]))
    let r = ImageRenderer(content: width == nil ? AnyView(pills) : AnyView(pills.frame(width: width)))
    r.scale = 1
    let image = r.cgImage
    return (Int(image?.width ?? 0), Int(image?.height ?? 0))
}

@MainActor
@Test func providerPillsWrapOntoFullRowsInsteadOfSqueezingTheirNames() {
    let names = BrainLaunch.providers.map(\.name)
    #expect(names.count >= 11, "too few providers to outgrow one row: \(names.count)")

    let one = pillRow(Array(names[0...0]), width: 480).h  // a single pill, on its own
    let gap = 4  // OBFlow's spacing argument at its only call site
    #expect(one == 30, "the expected pill height changed: \(one)pt")

    let wide = pillRow(names, width: nil)
    #expect(wide.h == one, "unconstrained is not one row: \(wide.h)pt vs \(one)pt")
    #expect(wide.w > 480, "the names fit in 480pt, so this proves nothing: \(wide.w)pt")

    let narrow = pillRow(names, width: 480)
    #expect(narrow.w == 480, "the row ignores the width it is given: \(narrow.w)pt")
    #expect(narrow.h > one, "nothing wrapped at 480pt: \(narrow.h)pt")
    let rows = (narrow.h + gap) / (one + gap)
    #expect((narrow.h + gap) % (one + gap) == 0,
            "\(narrow.h)pt is not whole \(one)pt rows: the names were squeezed, not wrapped")
    #expect(rows >= 2 && rows <= 3, "unexpectedly \(rows) rows for \(names.count) names")
}

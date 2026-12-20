#!/usr/bin/env swift
// Generate MiraYou's macOS AppIcon.icns from the ruby rocket mark.
// Usage: swift app/scripts/make_icon.swift [output.icns]
import AppKit
import CoreGraphics
import Foundation

let outPath = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "app/Resources/AppIcon.icns"

func color(_ hex: UInt32, alpha: CGFloat = 1.0) -> CGColor {
    CGColor(
        colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!,
        components: [
            CGFloat((hex >> 16) & 0xFF) / 255.0,
            CGFloat((hex >> 8) & 0xFF) / 255.0,
            CGFloat(hex & 0xFF) / 255.0,
            alpha,
        ]
    )!
}

let s2: CGFloat = 0.70710678

// Local rocket coords: a runs from tail (-25) to nose (+37), b across (+ toward lower-right).
struct RocketXf {
    var cx: CGFloat
    var cy: CGFloat
    var scale: CGFloat
    func p(_ a: CGFloat, _ b: CGFloat) -> CGPoint {
        CGPoint(x: cx + (a + b) * s2 * scale, y: cy + (-a + b) * s2 * scale)
    }
}

func bodyPath(_ x: RocketXf) -> CGPath {
    let p = CGMutablePath()
    let q = x.p
    p.move(to: q(37, 0))
    p.addCurve(to: q(17, 7.6), control1: q(31.5, 0), control2: q(23.5, 2.4))
    p.addLine(to: q(-6, 7.6))
    p.addLine(to: q(-14, 16.6))
    p.addCurve(to: q(-21, 15.8), control1: q(-16.6, 17.3), control2: q(-19.4, 17.0))
    p.addLine(to: q(-19, 7.6))
    p.addCurve(to: q(-19, -7.6), control1: q(-25.0, 5.2), control2: q(-25.0, -5.2))
    p.addLine(to: q(-21, -15.8))
    p.addCurve(to: q(-14, -16.6), control1: q(-19.4, -17.0), control2: q(-16.6, -17.3))
    p.addLine(to: q(-6, -7.6))
    p.addLine(to: q(17, -7.6))
    p.addCurve(to: q(37, 0), control1: q(23.5, -2.4), control2: q(31.5, 0))
    p.closeSubpath()
    return p
}

func porthole(_ x: RocketXf, r: CGFloat = 3.6) -> CGPath {
    let c = x.p(4, 0)
    let rr = r * x.scale
    return CGPath(ellipseIn: CGRect(x: c.x - rr, y: c.y - rr, width: rr * 2, height: rr * 2), transform: nil)
}

func flamePath(_ x: RocketXf) -> CGPath {
    let p = CGMutablePath()
    let q = x.p
    p.move(to: q(-19.5, 3.9))
    p.addCurve(to: q(-39, 0), control1: q(-25, 5.6), control2: q(-31, 5.2))
    p.addCurve(to: q(-19.5, -3.9), control1: q(-31, -5.2), control2: q(-25, -5.6))
    p.closeSubpath()
    return p
}

func gradient(_ colors: [(UInt32, CGFloat)], locations: [CGFloat]) -> CGGradient {
    let cs = CGColorSpace(name: CGColorSpace.sRGB)!
    return CGGradient(colorsSpace: cs, colors: colors.map { color($0.0, alpha: $0.1) } as CFArray, locations: locations)!
}

func fillGrad(_ ctx: CGContext, path: CGPath, from: CGPoint, to: CGPoint, colors: [(UInt32, CGFloat)], locations: [CGFloat]) {
    ctx.saveGState()
    ctx.addPath(path)
    ctx.setFillColor(color(colors[0].0))
    ctx.fillPath()
    ctx.restoreGState()
    ctx.saveGState()
    ctx.addPath(path)
    ctx.clip()
    ctx.drawLinearGradient(gradient(colors, locations: locations), start: from, end: to, options: [])
    ctx.restoreGState()
}

func drawIcon(size px: Int) -> NSBitmapImageRep {
    let s = CGFloat(px)
    let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil,
        pixelsWide: px,
        pixelsHigh: px,
        bitsPerSample: 8,
        samplesPerPixel: 4,
        hasAlpha: true,
        isPlanar: false,
        colorSpaceName: .deviceRGB,
        bytesPerRow: 0,
        bitsPerPixel: 0
    )!
    rep.size = NSSize(width: s, height: s)

    NSGraphicsContext.saveGraphicsState()
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!.cgContext
    let cs = CGColorSpace(name: CGColorSpace.sRGB)!

    // Flip to top-left origin so coordinates match SwiftUI directly.
    ctx.translateBy(x: 0, y: s)
    ctx.scaleBy(x: 1, y: -1)

    // Standard macOS Big Sur+ icon inset (~9.7% margin, continuous-feel rounded rect).
    let inset = s * (100.0 / 1024.0)
    let box = CGRect(x: inset, y: inset, width: s - 2 * inset, height: s - 2 * inset)
    let radius = box.width * 0.225
    let squircle = CGPath(roundedRect: box, cornerWidth: radius, cornerHeight: radius, transform: nil)

    // Subtle outer elevation shadow.
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: -s * 0.018), blur: s * 0.032, color: color(0x000000, alpha: 0.32))
    ctx.addPath(squircle)
    ctx.setFillColor(color(0x0E1222))
    ctx.fillPath()
    ctx.restoreGState()

    // Clip to squircle for background + glow + rim.
    ctx.saveGState()
    ctx.addPath(squircle)
    ctx.clip()

    // Stratos midnight gradient background.
    let bgGrad = CGGradient(
        colorsSpace: cs,
        colors: [color(0x1C233B), color(0x12172A), color(0x0B0E1A)] as CFArray,
        locations: [0.0, 0.55, 1.0]
    )!
    ctx.drawLinearGradient(
        bgGrad,
        start: CGPoint(x: box.minX, y: box.minY),
        end: CGPoint(x: box.maxX, y: box.maxY),
        options: []
    )

    // Soft ruby ambient glow behind the rocket.
    let glowGrad = CGGradient(
        colorsSpace: cs,
        colors: [color(0xD91C41, alpha: 0.34), color(0xD91C41, alpha: 0.10), color(0xD91C41, alpha: 0.0)] as CFArray,
        locations: [0.0, 0.45, 1.0]
    )!
    let glowCenter = CGPoint(x: box.midX + box.width * 0.04, y: box.midY + box.height * 0.06)
    ctx.drawRadialGradient(
        glowGrad,
        startCenter: glowCenter,
        startRadius: 0,
        endCenter: glowCenter,
        endRadius: box.width * 0.58,
        options: []
    )

    // Subtle crisp glass inner rim.
    ctx.addPath(squircle)
    ctx.setStrokeColor(color(0xFFFFFF, alpha: 0.14))
    ctx.setLineWidth(max(1.0, s * 0.008))
    ctx.strokePath()

    // Ruby rocket: design-space center (54.3, 45.8) in the 100-unit box.
    let u = box.width / 100.0
    let X = RocketXf(
        cx: box.minX + 54.3 * u,
        cy: box.minY + 45.8 * u,
        scale: u * (px <= 16 ? 1.16 : 1.10)
    )
    let body = bodyPath(X)
    let hole = porthole(X)

    // Soft drop shadow under the whole mark.
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: s * 0.012), blur: s * 0.040, color: color(0x000000, alpha: 0.42))
    ctx.addPath(body)
    ctx.setFillColor(color(0xD91C41))
    ctx.fillPath()
    ctx.restoreGState()

    // Ivory-to-ruby exhaust flame behind the body.
    fillGrad(
        ctx,
        path: flamePath(X),
        from: X.p(-20, 0),
        to: X.p(-41, 0),
        colors: [(0xFFF1EC, 1.0), (0xFFB3BE, 1.0), (0xFF5E78, 1.0)],
        locations: [0.0, 0.55, 1.0]
    )

    // Ruby body, lit from the nose.
    fillGrad(
        ctx,
        path: body,
        from: X.p(35, -12),
        to: X.p(-24, 15),
        colors: [(0xFF6A80, 1.0), (0xD91C41, 0.5), (0x9E0E2C, 1.0)],
        locations: [0.0, 0.55, 1.0]
    )

    // Warm ivory porthole with a subtle ruby reflection (skipped at tiny sizes).
    ctx.saveGState()
    ctx.addPath(hole)
    ctx.setFillColor(color(0xF5EFE8))
    ctx.fillPath()
    ctx.restoreGState()
    if px > 32 {
        let c = X.p(4, 0)
        let rr = 1.9 * X.scale
        ctx.saveGState()
        ctx.addPath(hole)
        ctx.clip()
        ctx.setFillColor(color(0xFF8A9C, alpha: 0.55))
        ctx.fillEllipse(in: CGRect(x: c.x - rr, y: c.y - rr + 1.0 * X.scale, width: rr * 2, height: rr * 2))
        ctx.restoreGState()
    }

    ctx.restoreGState()  // unclip squircle
    NSGraphicsContext.restoreGraphicsState()
    return rep
}

let fm = FileManager.default
let tmpDir = URL(fileURLWithPath: NSTemporaryDirectory()).appendingPathComponent("MiraYou-\(ProcessInfo.processInfo.processIdentifier).iconset")
try? fm.removeItem(at: tmpDir)
try fm.createDirectory(at: tmpDir, withIntermediateDirectories: true)

// iconset names: icon_<pt>x<pt>.png and the 2x variant with an "@2x" suffix.
let specs: [(String, Int)] = [16, 32, 128, 256, 512].flatMap { pt in
    [1, 2].map { scale in ("icon_\(pt)x\(pt)\(scale == 2 ? "@" + "2x" : "").png", pt * scale) }
}

for (name, px) in specs {
    let rep = drawIcon(size: px)
    let data = rep.representation(using: .png, properties: [:])!
    try data.write(to: tmpDir.appendingPathComponent(name))
}

let outURL = URL(fileURLWithPath: outPath)
try fm.createDirectory(at: outURL.deletingLastPathComponent(), withIntermediateDirectories: true)

let proc = Process()
proc.executableURL = URL(fileURLWithPath: "/usr/bin/iconutil")
proc.arguments = ["-c", "icns", tmpDir.path, "-o", outURL.path]
try proc.run()
proc.waitUntilExit()
guard proc.terminationStatus == 0 else {
    fputs("iconutil failed with status \(proc.terminationStatus)\n", stderr)
    exit(1)
}

// Keep a 512px preview copy only if MIRAYOU_ICON_PREVIEW is set.
if let preview = ProcessInfo.processInfo.environment["MIRAYOU_ICON_PREVIEW"], !preview.isEmpty {
    try? fm.removeItem(atPath: preview)
    try fm.copyItem(at: tmpDir.appendingPathComponent("icon_512x512.png"), to: URL(fileURLWithPath: preview))
}

try? fm.removeItem(at: tmpDir)
print("wrote \(outURL.path)")

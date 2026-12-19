# Homebrew cask template, filled at release: the Release workflow sets `version`
# and `sha256` (the SHA-256 of MiraYou-macOS.dmg as listed in SHA256SUMS) and
# attaches the filled mirayou.rb to the release. The zero placeholder below
# never matches a real download, so an unfilled cask fails closed.
cask "mirayou" do
  version "0.0.0"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"

  url "https://github.com/meadityabhi/mirayou/releases/download/v#{version}/MiraYou-macOS.dmg",
      verified: "github.com/meadityabhi/mirayou/"
  name "MiraYou"
  desc "Open-source voice and screen agent that clicks and types in your apps"
  # TODO(mirayou-host): the product domain is not confirmed, so the cask points at the
  # repo. Homebrew requires a homepage; do not invent a domain that does not resolve.
  homepage "https://github.com/meadityabhi/mirayou"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on arch: :arm64
  depends_on macos: ">= :sonoma"

  app "MiraYou.app"

  zap trash: [
    "~/.config/mirayou",
    "~/.mirayou",
    "~/Library/Application Support/MiraYou",
    "~/Library/Logs/MiraYou",
    "~/Library/Preferences/ai.mirayou.app.plist",
    # The names this cask installed under before the rename, for whoever
    # upgrades rather than migrates. `zap` runs only when the user asks to remove.
    "~/.config/freefall",
    "~/.freefall",
    "~/Library/Application Support/Freefall",
    "~/Library/Logs/Freefall",
    "~/Library/Preferences/ai.freefall.app.plist",
  ]

  caveats <<~EOS
    MiraYou is not notarized yet. The first time you open it, macOS blocks it:
    open System Settings > Privacy & Security and click Open Anyway.
  EOS
end

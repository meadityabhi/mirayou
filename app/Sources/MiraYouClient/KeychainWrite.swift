import Foundation
import Security

public enum KeychainWrite {
    public static func save(update: () -> OSStatus, insert: () -> OSStatus) -> Bool {
        let status = update()
        if status == errSecItemNotFound { return insert() == errSecSuccess }
        return status == errSecSuccess
    }
}

/// API keys live in the login Keychain as generic passwords (service
/// `ai.mirayou.app`, account = the env var name). They are never read back
/// into the UI, only "Saved in Keychain", and never written to files.
/// `MIRAYOU_KEYCHAIN_SERVICE` points tests at a throwaway service.
///
/// Keys saved before the MiraYou rename sit under `legacyService`; the app
/// moves them to `service` once at launch (`migrateLegacyKeys`). Account names
/// are env var names and never changed, so a move keeps them as they are.
public enum KeychainStore {
    /// Where keys are stored now, and where they were before the rename. The
    /// old service is only ever read to move an item, never written to.
    public static let newService = "ai.mirayou.app"
    static let legacyService = "ai.freefall.app"

    public static var service = ProcessInfo.processInfo.environment["MIRAYOU_KEYCHAIN_SERVICE"] ?? newService

    /// Every query takes the service explicitly so one move can read the old
    /// one and write the new one; the public calls default to `service`.
    @discardableResult
    public static func save(_ value: String, account: String, service: String = KeychainStore.service) -> Bool {
        let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
                                    kSecAttrService as String: service, kSecAttrAccount as String: account]
        let attributes: [String: Any] = [kSecValueData as String: Data(value.utf8),
                                         kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlocked]
        return KeychainWrite.save(
            update: { SecItemUpdate(query as CFDictionary, attributes as CFDictionary) },
            insert: { SecItemAdd(query.merging(attributes) { _, new in new } as CFDictionary, nil) }
        )
    }

    /// Only for handing the key to the brain process the app starts; never shown in the UI.
    public static func read(account: String, service: String = KeychainStore.service) -> String? {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account, kSecReturnData as String: true,
                                kSecMatchLimit as String: kSecMatchLimitOne]
        var out: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data else { return nil }
        return String(data: d, encoding: .utf8)
    }

    public static func has(account: String, service: String = KeychainStore.service) -> Bool {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account, kSecReturnAttributes as String: true]
        return SecItemCopyMatching(q as CFDictionary, nil) == errSecSuccess
    }

    @discardableResult
    public static func delete(account: String, service: String = KeychainStore.service) -> Bool {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: account]
        return SecItemDelete(q as CFDictionary) == errSecSuccess
    }

    /// The account names saved under this app's service (never the values).
    public static func accounts(service: String = KeychainStore.service) -> [String] {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecReturnAttributes as String: true, kSecMatchLimit as String: kSecMatchLimitAll]
        var out: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess,
              let items = out as? [[String: Any]] else { return [] }
        return items.compactMap { $0[kSecAttrAccount as String] as? String }.sorted()
    }

    /// The keys for `accounts` that are saved, as env var name -> value.
    public static func keys(for accounts: [String],
                           read: (String) -> String? = { KeychainStore.read(account: $0) }) -> [String: String] {
        var out: [String: String] = [:]
        for a in accounts { if let v = read(a), !v.isEmpty { out[a] = v } }
        return out
    }

    // MARK: - One-time move from the pre-rename service

    /// Move every key saved under `legacyService` into `service`: same account,
    /// same secret, then the old item is deleted. Called once at launch, before
    /// the brain starts, so a setup done before the rename keeps working.
    ///
    /// Nothing is ever lost to a Keychain hiccup: an item that cannot be read
    /// or copied stays under the old service and is tried again next launch,
    /// and an account that already exists under the new one keeps its value
    /// (only the older copy goes). No value is logged, printed or returned.
    @discardableResult
    public static func migrateLegacyKeys() -> Int {
        // A test service (`MIRAYOU_KEYCHAIN_SERVICE`) never pulls live keys into it.
        guard service == newService else { return 0 }
        return moveItems(from: legacyService, to: service)
    }

    /// One move pass between two services: every account of `from` ends up in
    /// `to` under the same name and secret, and the old item goes. `migrateLegacyKeys`
    /// runs it for the real pair; a test runs it between two throwaway services.
    /// Returns how many items left `from`.
    @discardableResult
    static func moveItems(from: String, to: String) -> Int {
        guard from != to else { return 0 }
        var moved = 0
        for account in accounts(service: from) {
            if !has(account: account, service: to) {
                // Nothing there yet: copy it. An item that cannot be read or
                // copied stays put, so a Keychain hiccup never loses a key.
                guard let value = read(account: account, service: from), !value.isEmpty else { continue }
                guard save(value, account: account, service: to) else { continue }
            }
            // Already under the new service (moved earlier, or saved again
            // after the rename): that value is the current one, so only the
            // older copy goes.
            if delete(account: account, service: from) { moved += 1 }
        }
        return moved
    }
}

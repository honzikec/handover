import Carbon
import Foundation

/// Register and release on the AppKit main thread, where Carbon dispatches events.
final class GlobalShortcut {
    private static let bindings = [
        (name: "⌃⇧H", key: kVK_ANSI_H, modifiers: controlKey | shiftKey),
        (name: "⌃⌥H", key: kVK_ANSI_H, modifiers: controlKey | optionKey),
        (name: "⌃⇧J", key: kVK_ANSI_J, modifiers: controlKey | shiftKey)
    ]
    private static let off = "Off"
    private static let preferenceKey = "HandoverGlobalShortcut"
    private static let signature: OSType = 0x484E4456 // HNDV
    static let choices: [String] = bindings.map(\.name) + [off]

    private let onPress: () -> Void
    private var handler: EventHandlerRef?
    private var hotKey: EventHotKeyRef?
    private var registrationID: UInt32 = 0
    private(set) var current = GlobalShortcut.off

    init(onPress: @escaping () -> Void) {
        self.onPress = onPress
        var type = EventTypeSpec(eventClass: OSType(kEventClassKeyboard),
                                 eventKind: UInt32(kEventHotKeyPressed))
        let context = Unmanaged.passUnretained(self).toOpaque()
        let status = InstallEventHandler(GetApplicationEventTarget(), { _, event, context in
            guard let event, let context else { return OSStatus(eventNotHandledErr) }
            var id = EventHotKeyID()
            let result = GetEventParameter(event, EventParamName(kEventParamDirectObject),
                                           EventParamType(typeEventHotKeyID), nil,
                                           MemoryLayout<EventHotKeyID>.size, nil, &id)
            let owner = Unmanaged<GlobalShortcut>.fromOpaque(context).takeUnretainedValue()
            guard result == noErr, id.signature == GlobalShortcut.signature,
                  owner.hotKey != nil, id.id == owner.registrationID else {
                return OSStatus(eventNotHandledErr)
            }
            owner.onPress()
            return noErr
        }, 1, &type, context, &handler)
        guard status == noErr else { return }

        // A temporary conflict should not overwrite the user's preferred shortcut.
        let preferred = UserDefaults.standard.string(forKey: Self.preferenceKey)
        if let preferred, activate(preferred) { return }
        for binding in Self.bindings where binding.name != preferred {
            if activate(binding.name) { return }
        }
    }

    @discardableResult
    func select(_ name: String) -> Bool {
        guard activate(name) else { return false }
        UserDefaults.standard.set(name, forKey: Self.preferenceKey)
        return true
    }

    private func activate(_ name: String) -> Bool {
        guard handler != nil else { return false }
        if current == name { return true }

        // Acquire the replacement first so a conflict leaves the old key working.
        var replacement: EventHotKeyRef?
        let id = EventHotKeyID(signature: Self.signature, id: registrationID &+ 1)
        if name != Self.off {
            guard let binding = Self.bindings.first(where: { $0.name == name }) else { return false }
            let status = RegisterEventHotKey(UInt32(binding.key), UInt32(binding.modifiers), id,
                                             GetApplicationEventTarget(), UInt32(kEventHotKeyExclusive),
                                             &replacement)
            guard status == noErr, replacement != nil else { return false }
        }
        if let hotKey, UnregisterEventHotKey(hotKey) != noErr {
            if let replacement { UnregisterEventHotKey(replacement) }
            return false
        }
        hotKey = replacement
        registrationID = id.id
        current = name
        return true
    }

    func invalidate() {
        if let hotKey { UnregisterEventHotKey(hotKey) }
        if let handler { RemoveEventHandler(handler) }
        hotKey = nil
        handler = nil
        current = Self.off
    }

    deinit { invalidate() }
}

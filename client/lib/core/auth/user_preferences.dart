import 'dart:convert';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/models/protocol.dart';

/// Device-local UX defaults persisted without modifying any repository source.
class UserPreferences {
  const UserPreferences({
    this.defaultIoMode = IoMode.textText,
    this.defaultReasoningMode = ReasoningMode.auto,
    this.defaultUseRag = true,
    this.defaultUseWeb = false,
    this.defaultToneEnabled = true,
    this.defaultHeadphonesFullDuplex = false,
    double ttsSpeed = 1.0,
    this.isDarkTheme = false,
  }) : ttsSpeed = ttsSpeed < 0.75
            ? 0.75
            : (ttsSpeed > 1.50 ? 1.50 : ttsSpeed);

  final IoMode defaultIoMode;
  final ReasoningMode defaultReasoningMode;
  final bool defaultUseRag;
  final bool defaultUseWeb;
  final bool defaultToneEnabled;
  final bool defaultHeadphonesFullDuplex;
  final double ttsSpeed;
  final bool isDarkTheme;

  UserPreferences copyWith({
    IoMode? defaultIoMode,
    ReasoningMode? defaultReasoningMode,
    bool? defaultUseRag,
    bool? defaultUseWeb,
    bool? defaultToneEnabled,
    bool? defaultHeadphonesFullDuplex,
    double? ttsSpeed,
    bool? isDarkTheme,
  }) =>
      UserPreferences(
        defaultIoMode: defaultIoMode ?? this.defaultIoMode,
        defaultReasoningMode: defaultReasoningMode ?? this.defaultReasoningMode,
        defaultUseRag: defaultUseRag ?? this.defaultUseRag,
        defaultUseWeb: defaultUseWeb ?? this.defaultUseWeb,
        defaultToneEnabled: defaultToneEnabled ?? this.defaultToneEnabled,
        defaultHeadphonesFullDuplex:
            defaultHeadphonesFullDuplex ?? this.defaultHeadphonesFullDuplex,
        ttsSpeed: ttsSpeed ?? this.ttsSpeed,
        isDarkTheme: isDarkTheme ?? this.isDarkTheme,
      );

  Map<String, dynamic> toJson() => {
        'default_io_mode': defaultIoMode.wireValue,
        'default_reasoning_mode': defaultReasoningMode.wireValue,
        'default_use_rag': defaultUseRag,
        'default_use_web': defaultUseWeb,
        'default_tone_enabled': defaultToneEnabled,
        'default_headphones_full_duplex': defaultHeadphonesFullDuplex,
        'tts_speed': ttsSpeed,
        'is_dark_theme': isDarkTheme,
      };

  factory UserPreferences.fromJson(Map<String, dynamic> json) {
    final ioWire = json['default_io_mode'] as String?;
    final reasonWire = json['default_reasoning_mode'] as String?;
    return UserPreferences(
      defaultIoMode: IoMode.values.firstWhere(
        (m) => m.wireValue == ioWire,
        orElse: () => IoMode.textText,
      ),
      defaultReasoningMode: ReasoningMode.values.firstWhere(
        (r) => r.wireValue == reasonWire,
        orElse: () => ReasoningMode.auto,
      ),
      defaultUseRag: json['default_use_rag'] as bool? ?? true,
      defaultUseWeb: json['default_use_web'] as bool? ?? false,
      defaultToneEnabled: json['default_tone_enabled'] as bool? ?? true,
      defaultHeadphonesFullDuplex:
          json['default_headphones_full_duplex'] as bool? ?? false,
      ttsSpeed: (json['tts_speed'] as num?)?.toDouble() ?? 1.0,
      isDarkTheme: json['is_dark_theme'] as bool? ?? false,
    );
  }
}

/// Reads and writes [UserPreferences] via [SecureKeyValueStore].
class UserPreferencesStore {
  UserPreferencesStore({SecureKeyValueStore? backend})
      : _backend = backend ?? FlutterSecureStorageAdapter();

  static const _kPrefsKey = 'aura_user_prefs_json';
  final SecureKeyValueStore _backend;

  Future<UserPreferences> load() async {
    final raw = await _backend.read(_kPrefsKey);
    if (raw == null || raw.trim().isEmpty) {
      return const UserPreferences();
    }
    try {
      final map = jsonDecode(raw) as Map<String, dynamic>;
      return UserPreferences.fromJson(map);
    } catch (_) {
      return const UserPreferences();
    }
  }

  Future<void> save(UserPreferences prefs) =>
      _backend.write(_kPrefsKey, jsonEncode(prefs.toJson()));
}

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/auth/user_preferences.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/sentiment/sentiment_classifier.dart';
import 'package:flutter_test/flutter_test.dart';

class _SpyVoicePort implements VoiceEnginePort {
  double speed = 1.0;

  @override
  Stream<String> get transcripts => const Stream.empty();
  @override
  Stream<double> get micLevel => const Stream.empty();
  @override
  Stream<double> get ttsLevel => const Stream.empty();
  @override
  Stream<bool> get isSpeakingStream => const Stream.empty();
  @override
  Future<void> startListening() async {}
  @override
  Future<void> stopListening() async {}
  @override
  Future<void> enqueueSentence(String sentence) async {}
  @override
  Future<void> interrupt() async {}
  @override
  Future<void> setHeadphonesFullDuplex(bool enabled) async {}
  @override
  Future<void> setTtsSpeed(double speed) async {
    this.speed = speed;
  }

  @override
  Future<void> dispose() async {}
}

void main() {
  test('UserPreferences persists defaults, clamps ttsSpeed, and configures ChatController', () async {
    final kv = InMemoryKeyValueStore();
    final prefsStore = UserPreferencesStore(backend: kv);

    await prefsStore.save(
      const UserPreferences(
        defaultIoMode: IoMode.speechSpeech,
        defaultReasoningMode: ReasoningMode.fast,
        defaultUseRag: false,
        defaultUseWeb: true,
        defaultToneEnabled: false,
        defaultHeadphonesFullDuplex: true,
        ttsSpeed: 2.5,
      ),
    );

    final loaded = await prefsStore.load();
    expect(loaded.defaultIoMode, IoMode.speechSpeech);
    expect(loaded.defaultReasoningMode, ReasoningMode.fast);
    expect(loaded.defaultUseRag, false);
    expect(loaded.defaultUseWeb, true);
    expect(loaded.defaultToneEnabled, false);
    expect(loaded.defaultHeadphonesFullDuplex, true);
    expect(loaded.ttsSpeed, 1.5); // clamped max

    final voice = _SpyVoicePort();
    final controller = ChatController(
      wsClient: AuraWsClient(
        config: AppConfig.localDev(),
        tokenStore: SecureTokenStore(backend: kv),
      ),
      sentimentClassifier: SentimentClassifier(),
      voicePort: voice,
      preferencesStore: prefsStore,
    );
    addTearDown(controller.dispose);

    await controller.loadUserPreferences();
    expect(controller.ioMode, IoMode.speechSpeech);
    expect(controller.reasoningMode, ReasoningMode.fast);
    expect(controller.useRag, false);
    expect(controller.useWeb, true);
    expect(controller.toneEnabled, false);
    expect(controller.ttsSpeed, 1.5);
    expect(voice.speed, 1.5);

    expect(const UserPreferences().isDarkTheme, true);

    await prefsStore.save(const UserPreferences(isDarkTheme: false));
    await controller.loadUserPreferences();
    expect(controller.isDarkTheme, false);
  });
}

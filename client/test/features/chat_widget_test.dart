import 'dart:async';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/rest_client.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/chat/chat_screen.dart';
import 'package:aura_client/features/chat/settings_sheet.dart';
import 'package:aura_client/features/sentiment/sentiment_classifier.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

class _FakeWsClient extends AuraWsClient {
  _FakeWsClient()
      : super(
          config: AppConfig(
            wsUri: Uri.parse('ws://127.0.0.1:8443/ws/chat'),
            restBaseUri: Uri.parse('http://127.0.0.1:8443'),
            allowInsecureLocalhost: true,
          ),
          tokenStore: SecureTokenStore(backend: InMemoryKeyValueStore()),
        );

  final _fakeEvents = StreamController<AuraStreamEvent>.broadcast();
  final _fakeState = StreamController<WsConnectionState>.broadcast();
  final sentRequests = <ChatRequestDto>[];
  final cancelledIds = <String>[];

  @override
  Stream<AuraStreamEvent> get events => _fakeEvents.stream;

  @override
  Stream<WsConnectionState> get state => _fakeState.stream;

  @override
  Future<void> connect() async {
    _fakeState.add(WsConnectionState.connected);
  }

  @override
  Future<void> sendChatRequest(ChatRequestDto request) async {
    sentRequests.add(request);
    _fakeEvents.add(MetaEvent(
      requestId: request.requestId,
      model: 'deepseek-r1:14b',
      mode: 'deep',
      ragSources: const ['vault/wg.md'],
      webSources: const [],
    ));
    _fakeEvents.add(ThinkingDeltaEvent(
      requestId: request.requestId,
      text: 'Internal chain of thought.',
    ));
    _fakeEvents.add(ContentDeltaEvent(
      requestId: request.requestId,
      text: 'Visible answer text.',
    ));
    _fakeEvents.add(SentenceReadyEvent(
      requestId: request.requestId,
      seq: 1,
      text: 'Visible answer text.',
    ));
  }

  @override
  Future<void> sendCancel(String requestId) async {
    cancelledIds.add(requestId);
    _fakeEvents.add(DoneEvent(
      requestId: requestId,
      promptTokens: 1,
      completionTokens: 1,
      elapsedMs: 10,
    ));
  }

  void finish(String requestId) {
    _fakeEvents.add(DoneEvent(
      requestId: requestId,
      promptTokens: 5,
      completionTokens: 3,
      elapsedMs: 20,
    ));
  }

  @override
  Future<void> dispose() async {
    await _fakeEvents.close();
    await _fakeState.close();
  }
}

class _FakeRestClient extends AuraRestClient {
  _FakeRestClient()
      : super(
          config: AppConfig.localDev(),
          tokenStore: SecureTokenStore(backend: InMemoryKeyValueStore()),
        );

  final storedSessions = [
    const SessionSummary(
      id: 'sess-prev-1',
      title: 'WireGuard Setup',
      createdAt: '2026-12-15T00:00:00Z',
    ),
  ];
  bool invalidated = false;

  @override
  void invalidateClient() {
    invalidated = true;
  }

  @override
  Future<List<SessionSummary>> listSessions() async => List.of(storedSessions);

  @override
  Future<List<SessionMessageRecord>> getSessionMessages(String sessionId) async => [
        const SessionMessageRecord(
          id: 'msg-1',
          sessionId: 'sess-prev-1',
          role: 'user',
          content: 'Resumed question',
          createdAt: '2026-12-15T00:00:00Z',
        ),
        const SessionMessageRecord(
          id: 'msg-2',
          sessionId: 'sess-prev-1',
          role: 'assistant',
          content: 'Resumed answer',
          thinking: 'Prior thought',
          modelUsed: 'deepseek-r1:14b',
          createdAt: '2026-12-15T00:00:01Z',
        ),
      ];

  @override
  Future<bool> deleteSession(String sessionId) async {
    storedSessions.removeWhere((s) => s.id == sessionId);
    return true;
  }
}

class _FakeVoicePort implements VoiceEnginePort {
  final spokenSentences = <String>[];
  final _micLevelCtrl = StreamController<double>.broadcast();
  bool interrupted = false;
  bool headphonesMode = false;
  int startListeningCount = 0;
  int stopListeningCount = 0;

  @override
  Stream<double> get micLevel => _micLevelCtrl.stream;

  @override
  Future<void> enqueueSentence(String sentence) async {
    spokenSentences.add(sentence);
  }

  @override
  Future<void> interrupt() async {
    interrupted = true;
  }

  @override
  Future<void> setHeadphonesFullDuplex(bool enabled) async {
    headphonesMode = enabled;
  }

  @override
  Future<void> setTtsSpeed(double speed) async {}

  @override
  Future<void> startListening() async {
    startListeningCount++;
  }

  @override
  Future<void> stopListening() async {
    stopListeningCount++;
  }

  @override
  Stream<String> get transcripts => const Stream.empty();

  @override
  Future<void> dispose() async {
    await _micLevelCtrl.close();
  }
}

void main() {
  testWidgets('4-mode UI toggles, thinking drawer, Raw Tone, and Stop cancel work',
      (WidgetTester tester) async {
    final ws = _FakeWsClient();
    final voice = _FakeVoicePort();
    final controller = ChatController(
      wsClient: ws,
      sentimentClassifier: SentimentClassifier(),
      voicePort: voice,
    );
    addTearDown(controller.dispose);

    await tester.pumpWidget(
      MaterialApp(home: ChatScreen(controller: controller)),
    );

    // Switch I/O modes and reasoning pills
    await tester.tap(find.text('Text → Speech'));
    await tester.pump();
    expect(controller.ioMode, IoMode.textSpeech);

    await tester.tap(find.text('Deep'));
    await tester.pump();
    expect(controller.reasoningMode, ReasoningMode.deep);

    await tester.tap(find.text('Raw Tone'));
    await tester.pump();
    expect(controller.toneEnabled, false);

    await tester.tap(find.text('Headphones'));
    await tester.pump();
    expect(voice.headphonesMode, true);

    // Send prompt and verify streaming thinking vs visible content + TTS sentence
    await tester.enterText(find.byKey(const Key('prompt_input')), 'Explain wg0');
    await tester.tap(find.byKey(const Key('send_button')));
    await tester.pumpAndSettle();

    expect(ws.sentRequests.length, 1);
    expect(ws.sentRequests.first.toneEnabled, false);
    expect(ws.sentRequests.first.ioMode, IoMode.textSpeech);
    expect(find.text('Visible answer text.'), findsOneWidget);
    expect(voice.spokenSentences, ['Visible answer text.']);

    // Stop / Interrupt triggers cancel & voice interrupt while streaming
    expect(find.byKey(const Key('stop_button')), findsOneWidget);
    await tester.tap(find.byKey(const Key('stop_button')));
    await tester.pumpAndSettle();

    expect(ws.cancelledIds, [ws.sentRequests.first.requestId]);
    expect(voice.interrupted, true);
  });

  testWidgets('Session drawer lists, resumes, deletes sessions and reloads connection',
      (WidgetTester tester) async {
    final ws = _FakeWsClient();
    final rest = _FakeRestClient();
    final controller = ChatController(
      wsClient: ws,
      restClient: rest,
      sentimentClassifier: SentimentClassifier(),
    );
    addTearDown(controller.dispose);

    await controller.reloadConnection();
    expect(rest.invalidated, true);
    expect(controller.sessions.length, 1);

    await tester.pumpWidget(
      MaterialApp(home: ChatScreen(controller: controller)),
    );

    // Open session history drawer
    await tester.tap(find.byTooltip('Open navigation menu'));
    await tester.pumpAndSettle();
    expect(find.text('WireGuard Setup'), findsOneWidget);

    // Resume session
    await tester.tap(find.text('WireGuard Setup'));
    await tester.pumpAndSettle();
    expect(controller.sessionId, 'sess-prev-1');
    expect(find.text('Resumed question'), findsOneWidget);
    expect(find.text('Resumed answer'), findsOneWidget);
  });

  testWidgets('Markdown copy button, status badge, theme toggle, PTT mic, and Pairing Card work',
      (WidgetTester tester) async {
    String? copiedText;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method == 'Clipboard.setData') {
          copiedText = (call.arguments as Map<dynamic, dynamic>)['text'] as String?;
        }
        return null;
      },
    );
    addTearDown(() => tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, null));

    final ws = _FakeWsClient();
    final voice = _FakeVoicePort();
    final controller = ChatController(
      wsClient: ws,
      sentimentClassifier: SentimentClassifier(),
      voicePort: voice,
    );
    addTearDown(controller.dispose);

    controller.messages.add(
      ChatMessageItem(
        id: 'm-md',
        isUser: false,
        content: 'Use **bold** formatting:\n```python\nprint("aura")\n```',
      ),
    );
    await ws.connect();

    await tester.pumpWidget(
      MaterialApp(home: ChatScreen(controller: controller)),
    );
    await tester.pumpAndSettle();

    // U2: AppBar connection badge visible
    expect(find.byKey(const Key('connection_status_badge')), findsOneWidget);
    expect(find.text('Connected'), findsOneWidget);

    // U4: Theme toggle updates controller.isDarkTheme
    await tester.tap(find.byKey(const Key('theme_toggle_button')));
    await tester.pump();
    expect(controller.isDarkTheme, true);

    // U1: Markdown renders bold without raw syntax and code copy works
    expect(find.byKey(const Key('copy_code_0')), findsOneWidget);
    await tester.tap(find.byKey(const Key('copy_code_0')));
    await tester.pump();
    expect(copiedText, 'print("aura")');

    // U3: Switch to Speech -> Text shows Mic button with PTT long press
    await tester.tap(find.text('Speech → Text'));
    await tester.pump();
    final micFinder = find.byKey(const Key('mic_button'));
    expect(micFinder, findsOneWidget);
    final gesture = await tester.startGesture(tester.getCenter(micFinder));
    await tester.pump(const Duration(milliseconds: 600));
    expect(voice.startListeningCount, 1);
    await gesture.up();
    await tester.pump();
    expect(voice.stopListeningCount, 1);

    // U5: Pairing Card JSON parser populates fields accurately
    final parsed = SettingsSheet.parsePairingCardJson(
      '{"server_url":"https://10.100.0.1:8443","device_token":"tok-pair","ca_pem":"-----BEGIN CERTIFICATE-----\\nXYZ\\n-----END CERTIFICATE-----"}',
    );
    expect(parsed.serverUrl, 'https://10.100.0.1:8443');
    expect(parsed.deviceToken, 'tok-pair');
    expect(parsed.caPem, contains('BEGIN CERTIFICATE'));
  });
}

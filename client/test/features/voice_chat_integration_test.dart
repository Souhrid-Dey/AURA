import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:aura_client/features/assets/asset_manager.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/sentiment/sentiment_classifier.dart';
import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

class _MockWsClient extends AuraWsClient {
  _MockWsClient()
      : super(
          config: AppConfig.localDev(),
          tokenStore: SecureTokenStore(backend: InMemoryKeyValueStore()),
        );

  final sentRequests = <ChatRequestDto>[];
  final cancelledIds = <String>[];
  final _eventCtrl = StreamController<AuraStreamEvent>.broadcast();

  @override
  Stream<AuraStreamEvent> get events => _eventCtrl.stream;

  void emitEvent(AuraStreamEvent ev) => _eventCtrl.add(ev);

  @override
  Future<void> sendChatRequest(ChatRequestDto dto) async {
    sentRequests.add(dto);
  }

  @override
  Future<void> sendCancel(String requestId) async {
    cancelledIds.add(requestId);
  }

  @override
  Future<void> dispose() async {
    await _eventCtrl.close();
  }
}

class _MockVoicePort implements VoiceEnginePort {
  final _transcriptCtrl = StreamController<String>.broadcast();
  final enqueuedSentences = <String>[];
  int startListeningCount = 0;
  int stopListeningCount = 0;
  int interruptCount = 0;
  bool headphones = false;

  @override
  Stream<String> get transcripts => _transcriptCtrl.stream;
  @override
  Stream<double> get micLevel => const Stream.empty();
  @override
  Stream<double> get ttsLevel => const Stream.empty();
  @override
  Stream<bool> get isSpeakingStream => const Stream.empty();

  void emitTranscript(String text) => _transcriptCtrl.add(text);

  @override
  Future<void> startListening() async {
    startListeningCount++;
  }

  @override
  Future<void> stopListening() async {
    stopListeningCount++;
  }

  @override
  Future<void> enqueueSentence(String sentence) async {
    enqueuedSentences.add(sentence);
  }

  @override
  Future<void> interrupt() async {
    interruptCount++;
  }

  @override
  Future<void> setHeadphonesFullDuplex(bool enabled) async {
    headphones = enabled;
  }

  @override
  Future<void> setTtsSpeed(double speed) async {}

  @override
  Future<void> dispose() async {
    await _transcriptCtrl.close();
  }
}

void main() {
  test('All 4 IoModes and post-init VoiceEnginePort wiring work end-to-end', () async {
    final ws = _MockWsClient();
    final voice = _MockVoicePort();
    final ctrl = ChatController(
      wsClient: ws,
      sentimentClassifier: SentimentClassifier(),
    );

    // Attach voice dynamically after construction (simulating async model setup)
    ctrl.attachVoicePort(voice);

    // 1. text_text -> no TTS on sentence_ready
    ctrl.setIoMode(IoMode.textText);
    await ctrl.sendMessage('hello text');
    final req1 = ws.sentRequests.last.requestId;
    ws.emitEvent(const SentenceReadyEvent(requestId: 'r1', text: 'Ignored TTS', seq: 0));
    await Future<void>.delayed(Duration.zero);
    expect(voice.enqueuedSentences, isEmpty);
    expect(req1, isNotEmpty);

    // 2. text_speech -> sentence_ready enqueues TTS, stop interrupts it
    ctrl.setIoMode(IoMode.textSpeech);
    await ctrl.sendMessage('read aloud');
    final req2 = ws.sentRequests.last.requestId;
    ws.emitEvent(SentenceReadyEvent(requestId: req2, text: 'Spoken reply.', seq: 0));
    await Future<void>.delayed(Duration.zero);
    expect(voice.enqueuedSentences, ['Spoken reply.']);

    await ctrl.stopCurrentRequest();
    expect(voice.interruptCount, 1);
    expect(ws.cancelledIds, [req2]);

    // 3. speech_text -> mic transcript triggers sendMessage, NO TTS output
    voice.enqueuedSentences.clear();
    ctrl.setIoMode(IoMode.speechText);
    await ctrl.toggleMicListening();
    expect(ctrl.isListening, true);
    expect(voice.startListeningCount, 1);

    voice.emitTranscript('spoken prompt');
    await Future<void>.delayed(Duration.zero);
    expect(ws.sentRequests.last.prompt, 'spoken prompt');
    expect(ws.sentRequests.last.ioMode, IoMode.speechText);
    final req3 = ws.sentRequests.last.requestId;
    ws.emitEvent(SentenceReadyEvent(requestId: req3, text: 'Should stay silent', seq: 0));
    await Future<void>.delayed(Duration.zero);
    expect(voice.enqueuedSentences, isEmpty);

    // 4. speech_speech -> transcript sends WS request AND enqueues TTS + headphones toggle
    ctrl.setIoMode(IoMode.speechSpeech);
    await ctrl.toggleHeadphonesFullDuplex(true);
    expect(voice.headphones, true);

    voice.emitTranscript('full voice turn');
    await Future<void>.delayed(Duration.zero);
    final req4 = ws.sentRequests.last.requestId;
    ws.emitEvent(SentenceReadyEvent(requestId: req4, text: 'Spoken back.', seq: 0));
    await Future<void>.delayed(Duration.zero);
    expect(voice.enqueuedSentences, ['Spoken back.']);

    // Switching back to text_text stops active mic listening cleanly
    ctrl.setIoMode(IoMode.textText);
    await Future<void>.delayed(Duration.zero);
    expect(ctrl.isListening, false);
    expect(voice.stopListeningCount, 1);

    ctrl.dispose();
    await voice.dispose();
    await ws.dispose();
  });

  test('ChatController prompts when assets missing and attaches voice once downloaded', () async {
    final tmpDir = await Directory.systemTemp.createTemp('aura_ctrl_assets_');
    addTearDown(() async => tmpDir.delete(recursive: true));

    final goodBytes = utf8.encode('stub-bytes');
    final goodHash = sha256.convert(goodBytes).toString();
    final manifestJson = jsonEncode({
      'assets': [
        {
          'id': 'silero_vad',
          'rel_path': 'vad/silero_vad.onnx',
          'url': 'https://example.org/silero_vad.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_preprocess',
          'rel_path': 'moonshine/preprocess.onnx',
          'url': 'https://example.org/preprocess.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'piper_model',
          'rel_path': 'piper/model.onnx',
          'url': 'https://example.org/model.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_model',
          'rel_path': 'sentiment/model_quantized.onnx',
          'url': 'https://example.org/model_quantized.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_vocab',
          'rel_path': 'sentiment/vocab.txt',
          'url': 'https://example.org/vocab.txt',
          'sha256': goodHash,
        },
      ],
    });

    final manager = RuntimeAssetManager(
      baseDir: tmpDir,
      manifestJson: manifestJson,
      httpClient: MockClient((_) async => http.Response.bytes(goodBytes, 200)),
    );

    final ws = _MockWsClient();
    final mockVoice = _MockVoicePort();
    var attachedWithAssets = false;
    final ctrl = ChatController(
      wsClient: ws,
      sentimentClassifier: SentimentClassifier(),
      assetManager: manager,
      voiceFactory: (assets) {
        attachedWithAssets = File(assets.sileroVadPath).existsSync();
        return mockVoice;
      },
    );

    await ctrl.checkModelAssets();
    expect(ctrl.assetBannerMessage, isNotNull);
    expect(ctrl.hasMissingModels, true);

    await ctrl.downloadAndInitializeModels();
    expect(ctrl.hasMissingModels, false);
    expect(ctrl.assetBannerMessage, isNull);
    expect(attachedWithAssets, true);

    await ctrl.toggleMicListening();
    expect(mockVoice.startListeningCount, 1);

    ctrl.dispose();
    await mockVoice.dispose();
    await ws.dispose();
  });

  test('ChatController.dispose closes owned SentimentClassifier', () async {
    final ws = _MockWsClient();
    final spy = _SpySentimentClassifier();
    final ctrl = ChatController(
      wsClient: ws,
      sentimentClassifier: spy,
      voicePort: _MockVoicePort(),
    );

    ctrl.dispose();
    await Future<void>.delayed(Duration.zero);
    expect(spy.disposeCalls, 1);
    await ws.dispose();
  });
}

class _SpySentimentClassifier extends SentimentClassifier {
  int disposeCalls = 0;

  @override
  Future<void> dispose() async {
    disposeCalls++;
    await super.dispose();
  }
}

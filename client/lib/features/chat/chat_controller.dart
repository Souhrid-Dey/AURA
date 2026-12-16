import 'dart:async';

import 'package:aura_client/core/auth/user_preferences.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/rest_client.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:aura_client/features/assets/asset_manager.dart';
import 'package:aura_client/features/sentiment/sentiment_classifier.dart';
import 'package:aura_client/features/voice/voice_isolate.dart';
import 'package:flutter/foundation.dart';
import 'package:uuid/uuid.dart';

/// Port implemented in Phase 5 by `VoiceEngineController` (Moonshine STT + Piper TTS).
abstract class VoiceEnginePort {
  Stream<String> get transcripts;
  Stream<double> get micLevel => const Stream.empty();
  Stream<double> get ttsLevel => const Stream.empty();
  Stream<bool> get isSpeakingStream => const Stream.empty();
  Future<void> startListening();
  Future<void> stopListening();
  Future<void> enqueueSentence(String sentence);
  Future<void> interrupt();
  Future<void> setHeadphonesFullDuplex(bool enabled);
  Future<void> setTtsSpeed(double speed) async {}
  Future<void> dispose();
}

class ChatMessageItem {
  ChatMessageItem({
    required this.id,
    required this.isUser,
    required this.content,
    this.thinking = '',
    this.model = '',
    this.mode = '',
    this.ragSources = const [],
    this.webSources = const [],
    this.memorySources = const [],
    this.sentiment,
  });

  final String id;
  final bool isUser;
  String content;
  String thinking;
  String model;
  String mode;
  List<String> ragSources;
  List<String> webSources;
  List<String> memorySources;
  Sentiment? sentiment;
}

class ChatController extends ChangeNotifier {
  ChatController({
    required AuraWsClient wsClient,
    required SentimentClassifier sentimentClassifier,
    AuraRestClient? restClient,
    VoiceEnginePort? voicePort,
    RuntimeAssetManager? assetManager,
    VoiceEnginePort Function(RuntimeAssets assets)? voiceFactory,
    UserPreferencesStore? preferencesStore,
  })  : _ws = wsClient,
        _sentiment = sentimentClassifier,
        _rest = restClient,
        _voice = voicePort,
        _modelsManager = assetManager,
        _prefsStore = preferencesStore,
        _voiceFactory =
            voiceFactory ?? ((assets) => VoiceEngineController(assets: assets)),
        sessionId = const Uuid().v4() {
    _wsSub = _ws.events.listen(_handleStreamEvent);
    _stateSub = _ws.state.listen((s) {
      connectionState = s;
      notifyListeners();
    });
    if (_voice != null) {
      _subscribeVoicePort(_voice!);
    }
  }

  final AuraWsClient _ws;
  final SentimentClassifier _sentiment;
  final AuraRestClient? _rest;
  final RuntimeAssetManager? _modelsManager;
  final UserPreferencesStore? _prefsStore;
  final VoiceEnginePort Function(RuntimeAssets assets) _voiceFactory;
  VoiceEnginePort? _voice;
  final _uuid = const Uuid();

  String sessionId;
  WsConnectionState connectionState = WsConnectionState.disconnected;

  IoMode ioMode = IoMode.textText;
  ReasoningMode reasoningMode = ReasoningMode.auto;
  bool useRag = true;
  bool useWeb = false;
  bool toneEnabled = true;
  bool headphonesFullDuplex = false;
  double ttsSpeed = 1.0;
  bool isDarkTheme = true;
  bool isListening = false;
  double currentMicLevel = 0.0;
  double currentTtsLevel = 0.0;
  bool isTtsPlaying = false;
  Sentiment lastDetectedSentiment = Sentiment.neutral;
  SystemStatus? systemStatus;
  bool hasMissingModels = false;
  bool isDownloadingModels = false;
  double modelDownloadProgress = 0.0;
  String? assetBannerMessage;

  final List<ChatMessageItem> messages = [];
  List<SessionSummary> sessions = [];
  List<MemoryRecordDto> memories = [];
  String? _activeRequestId;
  StreamSubscription<AuraStreamEvent>? _wsSub;
  StreamSubscription<WsConnectionState>? _stateSub;
  StreamSubscription<String>? _transcriptSub;
  StreamSubscription<double>? _micLevelSub;
  StreamSubscription<double>? _ttsLevelSub;
  StreamSubscription<bool>? _ttsPlayingSub;

  bool get isStreaming => _activeRequestId != null;

  OrbVisualState get orbVisualState {
    if (isTtsPlaying) return OrbVisualState.speaking;
    if (isListening) return OrbVisualState.listening;
    if (isStreaming) return OrbVisualState.thinking;
    return OrbVisualState.idle;
  }

  void _subscribeVoicePort(VoiceEnginePort port) {
    _transcriptSub?.cancel();
    _transcriptSub = port.transcripts.listen((spokenText) {
      if (spokenText.trim().isNotEmpty) {
        unawaited(sendMessage(spokenText));
      }
    });
    _micLevelSub?.cancel();
    _micLevelSub = port.micLevel.listen((level) {
      currentMicLevel = level.clamp(0.0, 1.0).toDouble();
      notifyListeners();
    });
    _ttsLevelSub?.cancel();
    _ttsLevelSub = port.ttsLevel.listen((level) {
      currentTtsLevel = level.clamp(0.0, 1.0).toDouble();
      notifyListeners();
    });
    _ttsPlayingSub?.cancel();
    _ttsPlayingSub = port.isSpeakingStream.listen((speaking) {
      isTtsPlaying = speaking;
      if (!speaking) {
        currentTtsLevel = 0.0;
      }
      notifyListeners();
    });
  }

  void attachVoicePort(VoiceEnginePort port) {
    _voice = port;
    _subscribeVoicePort(port);
    unawaited(port.setHeadphonesFullDuplex(headphonesFullDuplex));
    unawaited(port.setTtsSpeed(ttsSpeed));
  }

  Future<void> loadUserPreferences() async {
    final store = _prefsStore;
    if (store == null) return;
    final prefs = await store.load();
    ioMode = prefs.defaultIoMode;
    reasoningMode = prefs.defaultReasoningMode;
    useRag = prefs.defaultUseRag;
    useWeb = prefs.defaultUseWeb;
    toneEnabled = prefs.defaultToneEnabled;
    headphonesFullDuplex = prefs.defaultHeadphonesFullDuplex;
    ttsSpeed = prefs.ttsSpeed;
    isDarkTheme = prefs.isDarkTheme;
    await _voice?.setHeadphonesFullDuplex(headphonesFullDuplex);
    await _voice?.setTtsSpeed(ttsSpeed);
    notifyListeners();
  }

  Future<void> toggleThemeMode() async {
    isDarkTheme = !isDarkTheme;
    notifyListeners();
    final store = _prefsStore;
    if (store != null) {
      final current = await store.load();
      await store.save(current.copyWith(isDarkTheme: isDarkTheme));
    }
  }

  Future<void> refreshDiagnostics() async {
    final rest = _rest;
    if (rest == null) return;
    try {
      systemStatus = await rest.getSystemStatus();
      notifyListeners();
    } catch (_) {
      // Leave prior status unchanged on transient network failure.
    }
  }

  Future<void> setTtsSpeed(double speed) async {
    ttsSpeed = speed.clamp(0.75, 1.50).toDouble();
    await _voice?.setTtsSpeed(ttsSpeed);
    notifyListeners();
  }

  Future<void> checkModelAssets() async {
    final manager = _modelsManager;
    if (manager == null) return;
    final ready = await manager.checkStatus();
    if (!ready) {
      hasMissingModels = true;
      assetBannerMessage =
          'Offline voice & sentiment models are not downloaded yet.';
      notifyListeners();
      return;
    }
    await _initializeFromAssets(manager);
  }

  Future<void> downloadAndInitializeModels() async {
    final manager = _modelsManager;
    if (manager == null || isDownloadingModels) return;
    isDownloadingModels = true;
    modelDownloadProgress = 0.0;
    assetBannerMessage = 'Downloading offline voice & sentiment models...';
    notifyListeners();

    try {
      await _initializeFromAssets(
        manager,
        onProgress: (progress) {
          modelDownloadProgress = progress;
          notifyListeners();
        },
      );
    } catch (err) {
      hasMissingModels = true;
      assetBannerMessage = 'Model setup failed: $err';
    } finally {
      isDownloadingModels = false;
      notifyListeners();
    }
  }

  Future<void> _initializeFromAssets(
    RuntimeAssetManager manager, {
    void Function(double progress)? onProgress,
  }) async {
    final assets = await manager.ensureAssetsReady(onProgress: onProgress);
    if (!_sentiment.isReady) {
      try {
        await _sentiment.init(
          assets.sentimentModelPath,
          assets.sentimentVocabPath,
        );
      } catch (_) {
        // Leave fallback neutral sentiment active if ONNX session cannot load.
      }
    }
    if (_voice == null) {
      attachVoicePort(_voiceFactory(assets));
    }
    hasMissingModels = false;
    assetBannerMessage = null;
    notifyListeners();
  }

  void setIoMode(IoMode mode) {
    final wasVoiceOut = ioMode.usesVoiceOutput;
    ioMode = mode;
    if (!mode.usesMicInput && isListening) {
      isListening = false;
      unawaited(_voice?.stopListening());
    }
    if (wasVoiceOut && !mode.usesVoiceOutput) {
      unawaited(_voice?.interrupt());
    }
    notifyListeners();
  }

  void setReasoningMode(ReasoningMode mode) {
    reasoningMode = mode;
    notifyListeners();
  }

  void toggleRag(bool enabled) {
    useRag = enabled;
    notifyListeners();
  }

  void toggleWeb(bool enabled) {
    useWeb = enabled;
    notifyListeners();
  }

  void toggleToneEnabled(bool enabled) {
    toneEnabled = enabled;
    notifyListeners();
  }

  Future<void> toggleHeadphonesFullDuplex(bool enabled) async {
    headphonesFullDuplex = enabled;
    await _voice?.setHeadphonesFullDuplex(enabled);
    notifyListeners();
  }

  Future<void> toggleMicListening() async {
    final voice = _voice;
    if (voice == null) return;
    if (isListening) {
      await voice.stopListening();
      isListening = false;
      currentMicLevel = 0.0;
    } else {
      await voice.startListening();
      isListening = true;
    }
    notifyListeners();
  }

  Future<void> startPushToTalk() async {
    final voice = _voice;
    if (voice == null || isListening) return;
    await voice.startListening();
    isListening = true;
    notifyListeners();
  }

  Future<void> stopPushToTalk() async {
    final voice = _voice;
    if (voice == null || !isListening) return;
    await voice.stopListening();
    isListening = false;
    currentMicLevel = 0.0;
    notifyListeners();
  }

  void setAssetBanner(String? message) {
    assetBannerMessage = message;
    notifyListeners();
  }

  Future<void> sendMessage(String rawText) async {
    final prompt = rawText.trim();
    if (prompt.isEmpty) return;

    final detectedSentiment =
        toneEnabled ? await _sentiment.classify(prompt) : Sentiment.neutral;
    lastDetectedSentiment = detectedSentiment;

    final requestId = _uuid.v4();
    _activeRequestId = requestId;

    messages.add(
      ChatMessageItem(
        id: '${requestId}_user',
        isUser: true,
        content: prompt,
        sentiment: detectedSentiment,
      ),
    );
    messages.add(
      ChatMessageItem(
        id: requestId,
        isUser: false,
        content: '',
      ),
    );
    notifyListeners();

    try {
      await _ws.sendChatRequest(
        ChatRequestDto(
          requestId: requestId,
          sessionId: sessionId,
          prompt: prompt,
          sentiment: detectedSentiment,
          toneEnabled: toneEnabled,
          reasoningMode: reasoningMode,
          ioMode: ioMode,
          useRag: useRag,
          useWeb: useWeb,
        ),
      );
    } catch (err) {
      final idx = messages.lastIndexWhere((m) => m.id == requestId);
      if (idx != -1 && messages[idx].content.isEmpty) {
        messages[idx].content = '[SEND_ERROR] Failed to send request: $err';
      }
      if (_activeRequestId == requestId) {
        _activeRequestId = null;
      }
      notifyListeners();
    }
  }

  Future<void> stopCurrentRequest() async {
    final reqId = _activeRequestId;
    await _voice?.interrupt();
    if (reqId != null) {
      await _ws.sendCancel(reqId);
      _activeRequestId = null;
      notifyListeners();
    }
  }

  Future<String?> saveNoteToInbox(String title, String content) async {
    if (_rest == null) return null;
    return _rest.saveNote(title, content, const ['aura']);
  }

  Future<void> connectOnStartup() async {
    try {
      await _ws.connect();
      await refreshSessions();
    } catch (_) {
      // Unconfigured credentials on first launch remain non-blocking.
    }
  }

  Future<void> reloadConnection() async {
    _rest?.invalidateClient();
    await loadUserPreferences();
    await _ws.reconnect();
    await refreshSessions();
    notifyListeners();
  }

  Future<void> refreshSessions() async {
    if (_rest == null) return;
    try {
      sessions = await _rest.listSessions();
      notifyListeners();
    } catch (_) {
      // Ignore transient offline errors during session refresh.
    }
  }

  Future<void> selectSession(String targetSessionId) async {
    if (_rest == null) return;
    await stopCurrentRequest();
    final records = await _rest.getSessionMessages(targetSessionId);
    sessionId = targetSessionId;
    messages
      ..clear()
      ..addAll(
        records.map(
          (r) => ChatMessageItem(
            id: r.id,
            isUser: r.role == 'user',
            content: r.content,
            thinking: r.thinking ?? '',
            model: r.modelUsed ?? '',
            sentiment:
                r.sentiment != null ? Sentiment.fromWire(r.sentiment!) : null,
          ),
        ),
      );
    notifyListeners();
  }

  Future<void> startNewSession() async {
    await stopCurrentRequest();
    sessionId = _uuid.v4();
    messages.clear();
    notifyListeners();
  }

  Future<void> deleteSession(String targetSessionId) async {
    if (_rest == null) return;
    final deleted = await _rest.deleteSession(targetSessionId);
    if (deleted) {
      sessions = sessions.where((s) => s.id != targetSessionId).toList();
      if (sessionId == targetSessionId) {
        await startNewSession();
      } else {
        notifyListeners();
      }
    }
  }

  Future<void> loadMemories({String? kind}) async {
    if (_rest == null) return;
    try {
      memories = await _rest.listMemories(kind: kind);
      notifyListeners();
    } catch (_) {
      // Preserve prior list on transient failure.
    }
  }

  Future<void> addMemory(String content, {String? topicKey}) async {
    if (_rest == null || content.trim().isEmpty) return;
    final created = await _rest.createMemory(
      content: content.trim(),
      topicKey: topicKey,
    );
    memories = [created, ...memories.where((m) => m.id != created.id)];
    notifyListeners();
  }

  Future<void> deleteMemory(String memoryId) async {
    if (_rest == null) return;
    await _rest.deleteMemory(memoryId);
    memories = memories.where((m) => m.id != memoryId).toList();
    notifyListeners();
  }

  void _handleStreamEvent(AuraStreamEvent event) {
    final idx = messages.lastIndexWhere((m) => m.id == event.requestId);
    switch (event) {
      case MetaEvent():
        if (idx != -1) {
          messages[idx]
            ..model = event.model
            ..mode = event.mode
            ..ragSources = event.ragSources
            ..webSources = event.webSources
            ..memorySources = event.memorySources;
        }
      case ThinkingDeltaEvent():
        if (idx != -1) {
          messages[idx].thinking += event.text;
        }
      case ContentDeltaEvent():
        if (idx != -1) {
          messages[idx].content += event.text;
        }
      case SentenceReadyEvent():
        if (ioMode.usesVoiceOutput) {
          _voice?.enqueueSentence(event.text);
        }
      case DoneEvent():
        if (_activeRequestId == event.requestId) {
          _activeRequestId = null;
        }
      case ErrorEvent():
        if (idx != -1 && messages[idx].content.isEmpty) {
          messages[idx].content = '[${event.code}] ${event.message}';
        }
        if (_activeRequestId == event.requestId) {
          _activeRequestId = null;
        }
    }
    notifyListeners();
  }

  @override
  void dispose() {
    _wsSub?.cancel();
    _stateSub?.cancel();
    _transcriptSub?.cancel();
    _micLevelSub?.cancel();
    _ttsLevelSub?.cancel();
    _ttsPlayingSub?.cancel();
    unawaited(_voice?.dispose());
    unawaited(_sentiment.dispose());
    super.dispose();
  }
}

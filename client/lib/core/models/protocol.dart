/// Canonical wire protocol DTOs matching `contracts/ws_protocol.schema.json`
/// and `contracts/rest_api.schema.json`.
enum Sentiment {
  neutral('neutral'),
  stressed('stressed'),
  excited('excited'),
  frustrated('frustrated');

  const Sentiment(this.wireValue);
  final String wireValue;

  static Sentiment fromWire(String value) => Sentiment.values.firstWhere(
        (e) => e.wireValue == value,
        orElse: () => Sentiment.neutral,
      );
}

enum ReasoningMode {
  auto('auto'),
  fast('fast'),
  deep('deep');

  const ReasoningMode(this.wireValue);
  final String wireValue;
}

enum IoMode {
  textText('text_text', 'Text ↔ Text'),
  textSpeech('text_speech', 'Text → Speech'),
  speechText('speech_text', 'Speech → Text'),
  speechSpeech('speech_speech', 'Speech ↔ Speech');

  const IoMode(this.wireValue, this.label);
  final String wireValue;
  final String label;

  bool get usesMicInput =>
      this == IoMode.speechText || this == IoMode.speechSpeech;
  bool get usesVoiceOutput =>
      this == IoMode.textSpeech || this == IoMode.speechSpeech;
}

class ChatRequestDto {
  const ChatRequestDto({
    required this.requestId,
    required this.sessionId,
    required this.prompt,
    required this.sentiment,
    required this.toneEnabled,
    required this.reasoningMode,
    required this.ioMode,
    required this.useRag,
    required this.useWeb,
  });

  final String requestId;
  final String sessionId;
  final String prompt;
  final Sentiment sentiment;
  final bool toneEnabled;
  final ReasoningMode reasoningMode;
  final IoMode ioMode;
  final bool useRag;
  final bool useWeb;

  Map<String, dynamic> toJson() => {
        'type': 'chat_request',
        'request_id': requestId,
        'session_id': sessionId,
        'prompt': prompt,
        'sentiment': sentiment.wireValue,
        'tone_enabled': toneEnabled,
        'reasoning_mode': reasoningMode.wireValue,
        'io_mode': ioMode.wireValue,
        'use_rag': useRag,
        'use_web': useWeb,
      };
}

class CancelRequestDto {
  const CancelRequestDto({required this.requestId});

  final String requestId;

  Map<String, dynamic> toJson() => {
        'type': 'cancel',
        'request_id': requestId,
      };
}

sealed class AuraStreamEvent {
  const AuraStreamEvent({required this.requestId});
  final String requestId;

  factory AuraStreamEvent.fromJson(Map<String, dynamic> json) {
    final type = json['type'] as String? ?? '';
    final reqId = json['request_id'] as String? ?? '';
    return switch (type) {
      'meta' => MetaEvent(
          requestId: reqId,
          model: json['model'] as String? ?? '',
          mode: json['mode'] as String? ?? 'fast',
          ragSources:
              (json['rag_sources'] as List<dynamic>? ?? const []).cast<String>(),
          webSources:
              (json['web_sources'] as List<dynamic>? ?? const []).cast<String>(),
          memorySources: (json['memory_sources'] as List<dynamic>? ?? const [])
              .cast<String>(),
        ),
      'thinking_delta' => ThinkingDeltaEvent(
          requestId: reqId,
          text: json['text'] as String? ?? '',
        ),
      'content_delta' => ContentDeltaEvent(
          requestId: reqId,
          text: json['text'] as String? ?? '',
        ),
      'sentence_ready' => SentenceReadyEvent(
          requestId: reqId,
          seq: (json['seq'] as num?)?.toInt() ?? 0,
          text: json['text'] as String? ?? '',
        ),
      'done' => DoneEvent(
          requestId: reqId,
          promptTokens: (json['prompt_tokens'] as num?)?.toInt() ?? 0,
          completionTokens: (json['completion_tokens'] as num?)?.toInt() ?? 0,
          elapsedMs: (json['elapsed_ms'] as num?)?.toInt() ?? 0,
        ),
      'error' => ErrorEvent(
          requestId: reqId,
          code: json['code'] as String? ?? 'UNKNOWN',
          message: json['message'] as String? ?? 'Unknown error',
        ),
      _ => ErrorEvent(
          requestId: reqId,
          code: 'UNKNOWN_EVENT',
          message: 'Unsupported stream event type: $type',
        ),
    };
  }
}

final class MetaEvent extends AuraStreamEvent {
  const MetaEvent({
    required super.requestId,
    required this.model,
    required this.mode,
    required this.ragSources,
    required this.webSources,
    this.memorySources = const [],
  });

  final String model;
  final String mode;
  final List<String> ragSources;
  final List<String> webSources;
  final List<String> memorySources;
}

final class ThinkingDeltaEvent extends AuraStreamEvent {
  const ThinkingDeltaEvent({required super.requestId, required this.text});
  final String text;
}

final class ContentDeltaEvent extends AuraStreamEvent {
  const ContentDeltaEvent({required super.requestId, required this.text});
  final String text;
}

final class SentenceReadyEvent extends AuraStreamEvent {
  const SentenceReadyEvent({
    required super.requestId,
    required this.seq,
    required this.text,
  });

  final int seq;
  final String text;
}

final class DoneEvent extends AuraStreamEvent {
  const DoneEvent({
    required super.requestId,
    required this.promptTokens,
    required this.completionTokens,
    required this.elapsedMs,
  });

  final int promptTokens;
  final int completionTokens;
  final int elapsedMs;
}

final class ErrorEvent extends AuraStreamEvent {
  const ErrorEvent({
    required super.requestId,
    required this.code,
    required this.message,
  });

  final String code;
  final String message;
}

class SessionSummary {
  const SessionSummary({
    required this.id,
    required this.title,
    required this.createdAt,
  });

  final String id;
  final String? title;
  final String createdAt;

  factory SessionSummary.fromJson(Map<String, dynamic> json) => SessionSummary(
        id: json['id'] as String,
        title: json['title'] as String?,
        createdAt: json['created_at'] as String,
      );
}

class SessionMessageRecord {
  const SessionMessageRecord({
    required this.id,
    required this.sessionId,
    required this.role,
    required this.content,
    this.thinking,
    this.sentiment,
    this.modelUsed,
    this.tokenCount = 0,
    required this.createdAt,
  });

  final String id;
  final String sessionId;
  final String role;
  final String content;
  final String? thinking;
  final String? sentiment;
  final String? modelUsed;
  final int tokenCount;
  final String createdAt;

  factory SessionMessageRecord.fromJson(Map<String, dynamic> json) =>
      SessionMessageRecord(
        id: json['id'] as String,
        sessionId: json['session_id'] as String,
        role: json['role'] as String,
        content: json['content'] as String,
        thinking: json['thinking'] as String?,
        sentiment: json['sentiment'] as String?,
        modelUsed: json['model_used'] as String?,
        tokenCount: json['token_count'] as int? ?? 0,
        createdAt: json['created_at'] as String,
      );
}

class SystemStatus {
  const SystemStatus({
    required this.status,
    required this.fastModel,
    required this.deepModel,
    required this.numCtx,
    required this.ollamaReachable,
    required this.searxngReachable,
    required this.indexedFiles,
  });

  final String status;
  final String fastModel;
  final String deepModel;
  final int numCtx;
  final bool ollamaReachable;
  final bool searxngReachable;
  final int indexedFiles;

  factory SystemStatus.fromJson(Map<String, dynamic> json) => SystemStatus(
        status: json['status'] as String? ?? 'unknown',
        fastModel: json['fast_model'] as String? ?? '',
        deepModel: json['deep_model'] as String? ?? '',
        numCtx: (json['num_ctx'] as num?)?.toInt() ?? 4096,
        ollamaReachable: json['ollama_reachable'] as bool? ?? false,
        searxngReachable: json['searxng_reachable'] as bool? ?? false,
        indexedFiles: (json['indexed_files'] as num?)?.toInt() ?? 0,
      );
}

enum OrbVisualState { idle, listening, thinking, speaking }

class MemoryRecordDto {
  const MemoryRecordDto({
    required this.id,
    required this.kind,
    required this.topicKey,
    required this.content,
    required this.confidence,
    required this.updatedAt,
  });

  final String id;
  final String kind;
  final String topicKey;
  final String content;
  final double confidence;
  final String updatedAt;

  factory MemoryRecordDto.fromJson(Map<String, dynamic> json) =>
      MemoryRecordDto(
        id: json['id'] as String? ?? '',
        kind: json['kind'] as String? ?? 'fact',
        topicKey: json['topic_key'] as String? ?? '',
        content: json['content'] as String? ?? '',
        confidence: (json['confidence'] as num?)?.toDouble() ?? 1.0,
        updatedAt: json['updated_at'] as String? ?? '',
      );
}

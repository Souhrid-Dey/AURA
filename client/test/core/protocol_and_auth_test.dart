import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/theme/aura_theme.dart';
import 'package:aura_client/core/transport/tls_helper.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  test('AppConfig rejects insecure non-loopback ws:// URIs', () {
    expect(
      () => AppConfig(
        wsUri: Uri.parse('ws://10.100.0.1:8443/ws/chat'),
        restBaseUri: Uri.parse('https://10.100.0.1:8443'),
        allowInsecureLocalhost: false,
      ),
      throwsArgumentError,
    );

    final validLocal = AppConfig(
      wsUri: Uri.parse('ws://127.0.0.1:8443/ws/chat'),
      restBaseUri: Uri.parse('http://127.0.0.1:8443'),
      allowInsecureLocalhost: true,
    );
    expect(validLocal.wsUri.scheme, 'ws');

    final validWss = AppConfig(
      wsUri: Uri.parse('wss://10.100.0.1:8443/ws/chat'),
      restBaseUri: Uri.parse('https://10.100.0.1:8443'),
      allowInsecureLocalhost: false,
    );
    expect(validWss.wsUri.scheme, 'wss');
  });

  test('ChatRequestDto serializes matching contracts/ws_protocol.schema.json', () {
    const req = ChatRequestDto(
      requestId: '11111111-1111-4111-8111-111111111111',
      sessionId: '22222222-2222-4222-8222-222222222222',
      prompt: 'Check notes',
      sentiment: Sentiment.stressed,
      toneEnabled: true,
      reasoningMode: ReasoningMode.auto,
      ioMode: IoMode.speechSpeech,
      useRag: true,
      useWeb: false,
    );

    final json = req.toJson();
    expect(json['type'], 'chat_request');
    expect(json['request_id'], '11111111-1111-4111-8111-111111111111');
    expect(json['session_id'], '22222222-2222-4222-8222-222222222222');
    expect(json['sentiment'], 'stressed');
    expect(json['tone_enabled'], true);
    expect(json['reasoning_mode'], 'auto');
    expect(json['io_mode'], 'speech_speech');
    expect(json['use_rag'], true);
    expect(json['use_web'], false);
  });

  test('AuraStreamEvent.fromJson parses all 6 discriminated event variants', () {
    final events = [
      {
        'type': 'meta',
        'request_id': '11111111-1111-4111-8111-111111111111',
        'model': 'qwen3:4b',
        'mode': 'fast',
        'rag_sources': ['a.md'],
        'web_sources': <String>[],
      },
      {
        'type': 'thinking_delta',
        'request_id': '11111111-1111-4111-8111-111111111111',
        'text': 'step 1',
      },
      {
        'type': 'content_delta',
        'request_id': '11111111-1111-4111-8111-111111111111',
        'text': 'Hello.',
      },
      {
        'type': 'sentence_ready',
        'request_id': '11111111-1111-4111-8111-111111111111',
        'seq': 1,
        'text': 'Hello.',
      },
      {
        'type': 'done',
        'request_id': '11111111-1111-4111-8111-111111111111',
        'prompt_tokens': 10,
        'completion_tokens': 5,
        'elapsed_ms': 120,
      },
      {
        'type': 'error',
        'request_id': '11111111-1111-4111-8111-111111111111',
        'code': 'AUTH_FAILED',
        'message': 'Bad token',
      },
    ].map(AuraStreamEvent.fromJson).toList();

    expect(events[0], isA<MetaEvent>());
    expect(events[1], isA<ThinkingDeltaEvent>());
    expect(events[2], isA<ContentDeltaEvent>());
    expect(events[3], isA<SentenceReadyEvent>());
    expect(events[4], isA<DoneEvent>());
    expect(events[5], isA<ErrorEvent>());
  });

  test('InMemorySecureStorage backs SecureTokenStore cleanly', () async {
    final store = SecureTokenStore(backend: InMemoryKeyValueStore());
    expect(await store.readToken(), isNull);
    await store.writeToken('tok-abc');
    await store.writePinnedCaPem('---CA---');
    expect(await store.readToken(), 'tok-abc');
    expect(await store.readPinnedCaPem(), '---CA---');
    await store.clear();
    expect(await store.readToken(), isNull);
  });

  test('buildPinnedHttpClient requires valid CA PEM on remote wg0 hosts and stores mTLS fields', () async {
    expect(
      () => buildPinnedHttpClient(null, targetHost: '10.100.0.1'),
      throwsA(isA<TlsConfigurationException>()),
    );
    expect(
      () => buildPinnedHttpClient('not-a-valid-pem', targetHost: '10.100.0.1'),
      throwsA(isA<TlsConfigurationException>()),
    );
    // Loopback dev remains allowed when CA PEM is blank
    final localClient = buildPinnedHttpClient('', targetHost: '127.0.0.1');
    localClient.close(force: true);

    final store = SecureTokenStore(backend: InMemoryKeyValueStore());
    await store.writeClientCertPem('---CERT---');
    await store.writeClientKeyPem('---KEY---');
    expect(await store.readClientCertPem(), '---CERT---');
    expect(await store.readClientKeyPem(), '---KEY---');
    await store.clear();
    expect(await store.readClientCertPem(), isNull);
  });

  test('MetaEvent parses memorySources, MemoryRecordDto parses JSON, and AuraTheme defines purple-black-white palettes', () {
    final event = AuraStreamEvent.fromJson({
      'type': 'meta',
      'request_id': '11111111-1111-4111-8111-111111111111',
      'model': 'qwen3:4b',
      'mode': 'fast',
      'rag_sources': ['a.md'],
      'web_sources': <String>[],
      'memory_sources': ['fact:tea'],
    });
    expect(event, isA<MetaEvent>());
    expect((event as MetaEvent).memorySources, ['fact:tea']);

    final record = MemoryRecordDto.fromJson({
      'id': 'mem-1',
      'kind': 'fact',
      'topic_key': 'pref_tea',
      'content': 'User prefers oolong tea.',
      'confidence': 0.95,
      'updated_at': '2026-12-16T00:00:00Z',
    });
    expect(record.id, 'mem-1');
    expect(record.kind, 'fact');
    expect(record.topicKey, 'pref_tea');
    expect(record.content, 'User prefers oolong tea.');
    expect(record.confidence, 0.95);

    final dark = AuraTheme.dark();
    final light = AuraTheme.light();
    expect(dark.brightness, Brightness.dark);
    expect(dark.scaffoldBackgroundColor, const Color(0xFF090710));
    expect(dark.colorScheme.primary, const Color(0xFF8B5CF6));
    expect(light.brightness, Brightness.light);
    expect(light.colorScheme.primary, const Color(0xFF6D28D9));
  });
}

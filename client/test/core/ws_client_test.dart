import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/rest_client.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('AuraWsClient sends Bearer auth without Origin and streams events', () async {
    final receivedClientMessages = <Map<String, dynamic>>[];
    String? seenAuth;
    String? seenOrigin;

    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() async => server.close(force: true));

    server.listen((HttpRequest req) async {
      if (req.uri.path == '/ws/chat') {
        seenAuth = req.headers.value('authorization');
        seenOrigin = req.headers.value('origin');
        final ws = await WebSocketTransformer.upgrade(req);
        ws.listen((dynamic raw) {
          final msg = jsonDecode(raw as String) as Map<String, dynamic>;
          receivedClientMessages.add(msg);
          if (msg['type'] == 'chat_request') {
            final reqId = msg['request_id'] as String;
            ws.add(jsonEncode({
              'type': 'meta',
              'request_id': reqId,
              'model': 'qwen3:4b',
              'mode': 'fast',
              'rag_sources': <String>[],
              'web_sources': <String>[],
            }));
            ws.add(jsonEncode({
              'type': 'content_delta',
              'request_id': reqId,
              'text': 'Hello!',
            }));
            ws.add(jsonEncode({
              'type': 'sentence_ready',
              'request_id': reqId,
              'seq': 1,
              'text': 'Hello!',
            }));
            ws.add(jsonEncode({
              'type': 'done',
              'request_id': reqId,
              'prompt_tokens': 5,
              'completion_tokens': 2,
              'elapsed_ms': 25,
            }));
          }
        });
      }
    });

    final tokenStore = SecureTokenStore(backend: InMemoryKeyValueStore());
    await tokenStore.writeToken('tok-test-999');

    final config = AppConfig(
      wsUri: Uri.parse('ws://127.0.0.1:${server.port}/ws/chat'),
      restBaseUri: Uri.parse('http://127.0.0.1:${server.port}'),
      allowInsecureLocalhost: true,
    );

    final client = AuraWsClient(config: config, tokenStore: tokenStore);
    addTearDown(() async => client.dispose());

    final events = <AuraStreamEvent>[];
    final doneCompleter = Completer<void>();
    client.events.listen((ev) {
      events.add(ev);
      if (ev is DoneEvent && !doneCompleter.isCompleted) {
        doneCompleter.complete();
      }
    });

    await client.connect();
    await client.sendChatRequest(
      const ChatRequestDto(
        requestId: '11111111-1111-4111-8111-111111111111',
        sessionId: '22222222-2222-4222-8222-222222222222',
        prompt: 'Hi',
        sentiment: Sentiment.neutral,
        toneEnabled: true,
        reasoningMode: ReasoningMode.fast,
        ioMode: IoMode.textSpeech,
        useRag: true,
        useWeb: false,
      ),
    );
    await doneCompleter.future.timeout(const Duration(seconds: 5));

    expect(seenAuth, 'Bearer tok-test-999');
    expect(seenOrigin, isNull);
    expect(events.map((e) => e.runtimeType).toList(), [
      MetaEvent,
      ContentDeltaEvent,
      SentenceReadyEvent,
      DoneEvent,
    ]);

    await client.sendCancel('11111111-1111-4111-8111-111111111111');
    await Future<void>.delayed(const Duration(milliseconds: 50));
    expect(receivedClientMessages.last['type'], 'cancel');
  });

  test('AuraRestClient lists sessions and saves inbox note with Bearer auth', () async {
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() async => server.close(force: true));

    server.listen((HttpRequest req) async {
      if (req.headers.value('authorization') != 'Bearer rest-tok') {
        req.response.statusCode = 401;
        await req.response.close();
        return;
      }
      if (req.method == 'GET' && req.uri.path == '/api/v1/sessions') {
        req.response.headers.contentType = ContentType.json;
        req.response.write(jsonEncode([
          {
            'id': '22222222-2222-4222-8222-222222222222',
            'title': 'Notes',
            'created_at': '2026-12-15T00:00:00Z',
          }
        ]));
      } else if (req.method == 'POST' && req.uri.path == '/api/v1/notes/save') {
        req.response.headers.contentType = ContentType.json;
        req.response.write(jsonEncode({'saved_path': 'inbox/my-note.md'}));
      } else {
        req.response.statusCode = 404;
      }
      await req.response.close();
    });

    final tokenStore = SecureTokenStore(backend: InMemoryKeyValueStore());
    await tokenStore.writeToken('rest-tok');
    final rest = AuraRestClient(
      config: AppConfig(
        wsUri: Uri.parse('ws://127.0.0.1:${server.port}/ws/chat'),
        restBaseUri: Uri.parse('http://127.0.0.1:${server.port}'),
        allowInsecureLocalhost: true,
      ),
      tokenStore: tokenStore,
    );
    addTearDown(rest.dispose);

    final sessions = await rest.listSessions();
    expect(sessions.length, 1);
    expect(sessions.first.title, 'Notes');

    final saved = await rest.saveNote('My Note', 'Body text', ['aura']);
    expect(saved, 'inbox/my-note.md');
  });

  test('AppConfig.fromServerBaseUrl & dynamic client reload work with saved settings', () async {
    final wgCfg = AppConfig.fromServerBaseUrl('https://10.100.0.1:8443');
    expect(wgCfg.wsUri.toString(), 'wss://10.100.0.1:8443/ws/chat');
    expect(wgCfg.restBaseUri.toString(), 'https://10.100.0.1:8443');

    expect(
      () => AppConfig.fromServerBaseUrl('http://10.100.0.1:8443'),
      throwsArgumentError,
    );

    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() async => server.close(force: true));

    server.listen((HttpRequest req) async {
      if (req.uri.path == '/ws/chat') {
        final ws = await WebSocketTransformer.upgrade(req);
        await ws.close();
      } else if (req.uri.path == '/api/v1/sessions/sess-1/messages') {
        req.response.headers.contentType = ContentType.json;
        req.response.write(jsonEncode([
          {
            'id': 'm1',
            'session_id': 'sess-1',
            'role': 'user',
            'content': 'Saved prompt',
            'thinking': null,
            'sentiment': 'neutral',
            'model_used': null,
            'token_count': 2,
            'created_at': '2026-12-15T00:00:00Z',
          }
        ]));
        await req.response.close();
      } else {
        req.response.statusCode = 404;
        await req.response.close();
      }
    });

    final tokenStore = SecureTokenStore(backend: InMemoryKeyValueStore());
    await tokenStore.writeToken('dyn-tok');
    await tokenStore.writeServerBaseUrl('http://127.0.0.1:${server.port}');

    final fallback = AppConfig(
      wsUri: Uri.parse('ws://127.0.0.1:1/ws/chat'),
      restBaseUri: Uri.parse('http://127.0.0.1:1'),
      allowInsecureLocalhost: true,
    );

    final wsClient = AuraWsClient(config: fallback, tokenStore: tokenStore);
    addTearDown(wsClient.dispose);
    await wsClient.reconnect();

    final rest = AuraRestClient(config: fallback, tokenStore: tokenStore);
    addTearDown(rest.dispose);
    rest.invalidateClient();
    final msgs = await rest.getSessionMessages('sess-1');
    expect(msgs.length, 1);
    expect(msgs.first.content, 'Saved prompt');
  });

  test('AuraWsClient auto-reconnects after unexpected drop and RestClient reads /api/v1/status', () async {
    var wsConnections = 0;
    final secondConnected = Completer<void>();

    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() async => server.close(force: true));

    server.listen((HttpRequest req) async {
      if (req.uri.path == '/ws/chat') {
        wsConnections++;
        final connIdx = wsConnections;
        final ws = await WebSocketTransformer.upgrade(req);
        if (connIdx == 1) {
          await Future<void>.delayed(const Duration(milliseconds: 25));
          await ws.close(WebSocketStatus.goingAway, 'Simulated drop');
        } else {
          if (!secondConnected.isCompleted) {
            secondConnected.complete();
          }
        }
      } else if (req.uri.path == '/api/v1/status') {
        req.response.headers.contentType = ContentType.json;
        req.response.write(jsonEncode({
          'status': 'ok',
          'fast_model': 'qwen3:4b',
          'deep_model': 'deepseek-r1:14b',
          'num_ctx': 4096,
          'ollama_reachable': true,
          'searxng_reachable': true,
          'indexed_files': 7,
        }));
        await req.response.close();
      }
    });

    final tokenStore = SecureTokenStore(backend: InMemoryKeyValueStore());
    await tokenStore.writeToken('tok-reconn');

    final config = AppConfig(
      wsUri: Uri.parse('ws://127.0.0.1:${server.port}/ws/chat'),
      restBaseUri: Uri.parse('http://127.0.0.1:${server.port}'),
      allowInsecureLocalhost: true,
    );

    final wsClient = AuraWsClient(
      config: config,
      tokenStore: tokenStore,
      reconnectBaseDelay: const Duration(milliseconds: 20),
    );
    addTearDown(wsClient.dispose);

    await wsClient.connect();
    await secondConnected.future.timeout(const Duration(seconds: 3));
    expect(wsConnections, greaterThanOrEqualTo(2));

    final rest = AuraRestClient(config: config, tokenStore: tokenStore);
    addTearDown(rest.dispose);
    final status = await rest.getSystemStatus();
    expect(status.fastModel, 'qwen3:4b');
    expect(status.deepModel, 'deepseek-r1:14b');
    expect(status.numCtx, 4096);
    expect(status.ollamaReachable, true);
    expect(status.indexedFiles, 7);
  });

  test('AuraRestClient lists, creates, and deletes 2nd-brain memories cleanly', () async {
    String? createdBody;
    String? deletedPath;

    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() async => server.close(force: true));

    server.listen((HttpRequest req) async {
      if (req.uri.path == '/api/v1/memories' && req.method == 'GET') {
        req.response.headers.contentType = ContentType.json;
        req.response.write(jsonEncode([
          {
            'id': 'mem-1',
            'kind': 'fact',
            'topic_key': 'tea',
            'content': 'Drinks oolong tea.',
            'confidence': 0.92,
            'updated_at': '2026-12-16T00:00:00Z',
          }
        ]));
        await req.response.close();
      } else if (req.uri.path == '/api/v1/memories' && req.method == 'POST') {
        createdBody = await utf8.decoder.bind(req).join();
        req.response.statusCode = 201;
        req.response.headers.contentType = ContentType.json;
        req.response.write(jsonEncode({
          'id': 'mem-2',
          'kind': 'fact',
          'topic_key': 'pinned_note',
          'content': 'Always format timestamps UTC.',
          'confidence': 1.0,
          'updated_at': '2026-12-16T00:01:00Z',
        }));
        await req.response.close();
      } else if (req.uri.path == '/api/v1/memories/mem-2' && req.method == 'DELETE') {
        deletedPath = req.uri.path;
        req.response.statusCode = 200;
        req.response.headers.contentType = ContentType.json;
        req.response.write(jsonEncode({'deleted': 'mem-2'}));
        await req.response.close();
      } else {
        req.response.statusCode = 404;
        await req.response.close();
      }
    });

    final tokenStore = SecureTokenStore(backend: InMemoryKeyValueStore());
    await tokenStore.writeToken('tok-mem');

    final config = AppConfig(
      wsUri: Uri.parse('ws://127.0.0.1:${server.port}/ws/chat'),
      restBaseUri: Uri.parse('http://127.0.0.1:${server.port}'),
      allowInsecureLocalhost: true,
    );

    final rest = AuraRestClient(config: config, tokenStore: tokenStore);
    addTearDown(rest.dispose);

    final listed = await rest.listMemories();
    expect(listed.length, 1);
    expect(listed.first.topicKey, 'tea');

    final created = await rest.createMemory(
      content: 'Always format timestamps UTC.',
      topicKey: 'pinned_note',
    );
    expect(created.id, 'mem-2');
    expect(createdBody, contains('Always format timestamps UTC.'));

    await rest.deleteMemory('mem-2');
    expect(deletedPath, '/api/v1/memories/mem-2');
  });

  test('AuraWsClient enforces connectTimeout cleanly', () async {
    final tokenStore = SecureTokenStore(backend: InMemoryKeyValueStore());
    await tokenStore.writeToken('tok-timeout');
    final client = AuraWsClient(
      config: AppConfig(
        wsUri: Uri.parse('ws://127.0.0.1:1/ws/chat'),
        restBaseUri: Uri.parse('http://127.0.0.1:1'),
        allowInsecureLocalhost: true,
      ),
      tokenStore: tokenStore,
      connectTimeout: const Duration(milliseconds: 50),
    );
    addTearDown(client.dispose);

    expect(client.pingInterval, const Duration(seconds: 25));
    await expectLater(client.connect(), throwsA(anything));
  });
}

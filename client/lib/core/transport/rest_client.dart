import 'dart:convert';
import 'dart:io';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/tls_helper.dart';
import 'package:http/io_client.dart';

/// Authenticated, TLS-pinned REST client for session history and vault actions.
class AuraRestClient {
  AuraRestClient({
    required this.config,
    required this.tokenStore,
  });

  static const Duration requestTimeout = Duration(seconds: 15);

  final AppConfig config;
  final SecureTokenStore tokenStore;
  IOClient? _client;

  void invalidateClient() {
    _client?.close();
    _client = null;
  }

  Future<IOClient> _getClient() async {
    if (_client != null) return _client!;
    final effectiveConfig = await resolveAppConfig(tokenStore, config);
    final caPem = await tokenStore.readPinnedCaPem();
    final clientCertPem = await tokenStore.readClientCertPem();
    final clientKeyPem = await tokenStore.readClientKeyPem();
    _client = IOClient(
      buildPinnedHttpClient(
        caPem,
        targetHost: effectiveConfig.restBaseUri.host,
        clientCertPem: clientCertPem,
        clientKeyPem: clientKeyPem,
      ),
    );
    return _client!;
  }

  Future<Map<String, String>> _authHeaders() async {
    final token = await tokenStore.readToken();
    if (token == null || token.trim().isEmpty) {
      throw StateError('Missing device Bearer token.');
    }
    return {
      'Authorization': 'Bearer ${token.trim()}',
      'Content-Type': 'application/json',
    };
  }

  Future<Uri> _endpoint(String path) async {
    final effectiveConfig = await resolveAppConfig(tokenStore, config);
    return effectiveConfig.restBaseUri.resolve(path);
  }

  Future<List<SessionSummary>> listSessions() async {
    final client = await _getClient();
    final resp = await client.get(
      await _endpoint('/api/v1/sessions'),
      headers: await _authHeaders(),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.ok) {
      throw HttpException('Failed to list sessions (${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as List<dynamic>;
    return decoded
        .cast<Map<String, dynamic>>()
        .map(SessionSummary.fromJson)
        .toList();
  }

  Future<List<SessionMessageRecord>> getSessionMessages(
    String sessionId,
  ) async {
    final client = await _getClient();
    final resp = await client.get(
      await _endpoint('/api/v1/sessions/$sessionId/messages'),
      headers: await _authHeaders(),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.ok) {
      throw HttpException(
        'Failed to load session messages (${resp.statusCode})',
      );
    }
    final decoded = jsonDecode(resp.body) as List<dynamic>;
    return decoded
        .cast<Map<String, dynamic>>()
        .map(SessionMessageRecord.fromJson)
        .toList();
  }

  Future<bool> deleteSession(String sessionId) async {
    final client = await _getClient();
    final resp = await client.delete(
      await _endpoint('/api/v1/sessions/$sessionId'),
      headers: await _authHeaders(),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.ok) {
      throw HttpException('Failed to delete session (${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    return decoded['deleted'] == true;
  }

  Future<String> saveNote(
    String title,
    String content,
    List<String> tags,
  ) async {
    final client = await _getClient();
    final resp = await client.post(
      await _endpoint('/api/v1/notes/save'),
      headers: await _authHeaders(),
      body: jsonEncode({
        'title': title,
        'content': content,
        'tags': tags,
      }),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.ok) {
      throw HttpException('Failed to save note (${resp.statusCode}): ${resp.body}');
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    return decoded['saved_path'] as String;
  }

  Future<SystemStatus> getSystemStatus() async {
    final client = await _getClient();
    final resp = await client.get(
      await _endpoint('/api/v1/status'),
      headers: await _authHeaders(),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.ok) {
      throw HttpException('Failed to fetch system status (${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    return SystemStatus.fromJson(decoded);
  }

  Future<List<MemoryRecordDto>> listMemories({String? kind}) async {
    final client = await _getClient();
    final path = kind != null && kind.isNotEmpty
        ? '/api/v1/memories?kind=${Uri.encodeQueryComponent(kind)}'
        : '/api/v1/memories';
    final resp = await client.get(
      await _endpoint(path),
      headers: await _authHeaders(),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.ok) {
      throw HttpException('Failed to list memories (${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as List<dynamic>;
    return decoded
        .cast<Map<String, dynamic>>()
        .map(MemoryRecordDto.fromJson)
        .toList();
  }

  Future<MemoryRecordDto> createMemory({
    required String content,
    String kind = 'fact',
    String? topicKey,
  }) async {
    final client = await _getClient();
    final resp = await client.post(
      await _endpoint('/api/v1/memories'),
      headers: await _authHeaders(),
      body: jsonEncode({
        'content': content,
        'kind': kind,
        if (topicKey != null && topicKey.trim().isNotEmpty)
          'topic_key': topicKey.trim(),
      }),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.created && resp.statusCode != HttpStatus.ok) {
      throw HttpException('Failed to create memory (${resp.statusCode})');
    }
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    return MemoryRecordDto.fromJson(decoded);
  }

  Future<void> deleteMemory(String memoryId) async {
    final client = await _getClient();
    final resp = await client.delete(
      await _endpoint('/api/v1/memories/${Uri.encodeComponent(memoryId)}'),
      headers: await _authHeaders(),
    ).timeout(requestTimeout);
    if (resp.statusCode != HttpStatus.ok) {
      throw HttpException('Failed to delete memory (${resp.statusCode})');
    }
  }

  void dispose() {
    _client?.close();
    _client = null;
  }
}

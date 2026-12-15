import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/tls_helper.dart';
import 'package:web_socket_channel/io.dart';

enum WsConnectionState { disconnected, connecting, connected, error }

/// Authenticated, TLS-pinned WebSocket streaming client without browser Origin headers.
class AuraWsClient {
  AuraWsClient({
    required this.config,
    required this.tokenStore,
  });

  final AppConfig config;
  final SecureTokenStore tokenStore;

  final _eventController = StreamController<AuraStreamEvent>.broadcast();
  final _stateController = StreamController<WsConnectionState>.broadcast();

  IOWebSocketChannel? _channel;
  StreamSubscription<dynamic>? _sub;
  HttpClient? _httpClient;
  bool _disposed = false;
  int _reconnectAttempt = 0;

  Stream<AuraStreamEvent> get events => _eventController.stream;
  Stream<WsConnectionState> get state => _stateController.stream;

  Future<void> connect() async {
    if (_disposed) return;
    _stateController.add(WsConnectionState.connecting);

    final token = await tokenStore.readToken();
    if (token == null || token.trim().isEmpty) {
      _stateController.add(WsConnectionState.error);
      throw StateError('Missing device Bearer token in secure storage.');
    }

    final effectiveConfig = await resolveAppConfig(tokenStore, config);
    final caPem = await tokenStore.readPinnedCaPem();
    final clientCertPem = await tokenStore.readClientCertPem();
    final clientKeyPem = await tokenStore.readClientKeyPem();
    _httpClient?.close(force: true);
    _httpClient = buildPinnedHttpClient(
      caPem,
      targetHost: effectiveConfig.wsUri.host,
      clientCertPem: clientCertPem,
      clientKeyPem: clientKeyPem,
    );

    try {
      final socket = await WebSocket.connect(
        effectiveConfig.wsUri.toString(),
        headers: {'Authorization': 'Bearer ${token.trim()}'},
        customClient: _httpClient,
      );
      _reconnectAttempt = 0;
      _channel = IOWebSocketChannel(socket);
      _stateController.add(WsConnectionState.connected);

      _sub = _channel!.stream.listen(
        (dynamic raw) {
          if (raw is String) {
            final map = jsonDecode(raw) as Map<String, dynamic>;
            _eventController.add(AuraStreamEvent.fromJson(map));
          }
        },
        onError: (Object err) {
          _stateController.add(WsConnectionState.error);
        },
        onDone: () {
          if (!_disposed) {
            _stateController.add(WsConnectionState.disconnected);
          }
        },
      );
    } catch (e) {
      _stateController.add(WsConnectionState.error);
      rethrow;
    }
  }

  Future<void> reconnect() async {
    if (_disposed) return;
    await _sub?.cancel();
    _sub = null;
    await _channel?.sink.close();
    _channel = null;
    _reconnectAttempt = 0;
    await connect();
  }

  Future<void> reconnectWithBackoff() async {
    if (_disposed) return;
    final delaySec = (1 << _reconnectAttempt).clamp(1, 30);
    _reconnectAttempt++;
    await Future<void>.delayed(Duration(seconds: delaySec));
    if (!_disposed) {
      await connect();
    }
  }

  Future<void> sendChatRequest(ChatRequestDto request) async {
    if (_channel == null) {
      await connect();
    }
    _channel!.sink.add(jsonEncode(request.toJson()));
  }

  Future<void> sendCancel(String requestId) async {
    if (_channel == null) return;
    final dto = CancelRequestDto(requestId: requestId);
    _channel!.sink.add(jsonEncode(dto.toJson()));
  }

  Future<void> dispose() async {
    _disposed = true;
    await _sub?.cancel();
    await _channel?.sink.close();
    _httpClient?.close(force: true);
    await _eventController.close();
    await _stateController.close();
  }
}

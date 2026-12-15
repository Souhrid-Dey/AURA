import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Minimal key-value interface so tests can swap in-memory storage cleanly.
abstract class SecureKeyValueStore {
  Future<String?> read(String key);
  Future<void> write(String key, String value);
  Future<void> delete(String key);
}

class FlutterSecureStorageAdapter implements SecureKeyValueStore {
  FlutterSecureStorageAdapter([FlutterSecureStorage? storage])
      : _storage = storage ?? const FlutterSecureStorage();

  final FlutterSecureStorage _storage;

  @override
  Future<String?> read(String key) => _storage.read(key: key);

  @override
  Future<void> write(String key, String value) =>
      _storage.write(key: key, value: value);

  @override
  Future<void> delete(String key) => _storage.delete(key: key);
}

class InMemoryKeyValueStore implements SecureKeyValueStore {
  final Map<String, String> _data = {};

  @override
  Future<String?> read(String key) async => _data[key];

  @override
  Future<void> write(String key, String value) async {
    _data[key] = value;
  }

  @override
  Future<void> delete(String key) async {
    _data.remove(key);
  }
}

/// Stores device Bearer token, pinned CA certificate PEM, and endpoint URIs
/// exclusively in Android Keystore / Windows DPAPI via `flutter_secure_storage`.
class SecureTokenStore {
  SecureTokenStore({SecureKeyValueStore? backend})
      : _backend = backend ?? FlutterSecureStorageAdapter();

  static const _kDeviceToken = 'aura_device_token';
  static const _kPinnedCaPem = 'aura_pinned_ca_pem';
  static const _kServerBaseUrl = 'aura_server_base_url';
  static const _kClientCertPem = 'aura_client_cert_pem';
  static const _kClientKeyPem = 'aura_client_key_pem';

  final SecureKeyValueStore _backend;

  Future<String?> readToken() => _backend.read(_kDeviceToken);
  Future<void> writeToken(String token) => _backend.write(_kDeviceToken, token);

  Future<String?> readPinnedCaPem() => _backend.read(_kPinnedCaPem);
  Future<void> writePinnedCaPem(String pem) =>
      _backend.write(_kPinnedCaPem, pem);

  Future<String?> readServerBaseUrl() => _backend.read(_kServerBaseUrl);
  Future<void> writeServerBaseUrl(String url) =>
      _backend.write(_kServerBaseUrl, url);

  Future<String?> readClientCertPem() => _backend.read(_kClientCertPem);
  Future<void> writeClientCertPem(String pem) =>
      _backend.write(_kClientCertPem, pem);

  Future<String?> readClientKeyPem() => _backend.read(_kClientKeyPem);
  Future<void> writeClientKeyPem(String pem) =>
      _backend.write(_kClientKeyPem, pem);

  Future<void> clear() async {
    await _backend.delete(_kDeviceToken);
    await _backend.delete(_kPinnedCaPem);
    await _backend.delete(_kServerBaseUrl);
    await _backend.delete(_kClientCertPem);
    await _backend.delete(_kClientKeyPem);
  }
}

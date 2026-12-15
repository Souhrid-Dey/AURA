import 'package:aura_client/core/auth/token_store.dart';

/// Validated endpoint and security configuration for the AURA client.
class AppConfig {
  AppConfig({
    required this.wsUri,
    required this.restBaseUri,
    this.allowInsecureLocalhost = false,
  }) {
    final isLoopback =
        wsUri.host == '127.0.0.1' ||
        wsUri.host == 'localhost' ||
        wsUri.host == '::1';

    if (wsUri.scheme == 'ws') {
      if (!allowInsecureLocalhost || !isLoopback) {
        throw ArgumentError(
          'Unencrypted ws:// is only allowed on loopback when allowInsecureLocalhost=true.',
        );
      }
    } else if (wsUri.scheme != 'wss') {
      throw ArgumentError('WebSocket URI must use wss:// or loopback ws://.');
    }

    if (restBaseUri.scheme == 'http') {
      final restLoopback =
          restBaseUri.host == '127.0.0.1' ||
          restBaseUri.host == 'localhost' ||
          restBaseUri.host == '::1';
      if (!allowInsecureLocalhost || !restLoopback) {
        throw ArgumentError(
          'Unencrypted http:// is only allowed on loopback when allowInsecureLocalhost=true.',
        );
      }
    } else if (restBaseUri.scheme != 'https') {
      throw ArgumentError('REST URI must use https:// or loopback http://.');
    }
  }

  factory AppConfig.localDev() => AppConfig(
        wsUri: Uri.parse('wss://127.0.0.1:8443/ws/chat'),
        restBaseUri: Uri.parse('https://127.0.0.1:8443'),
        allowInsecureLocalhost: false,
      );

  /// Derives validated REST + WebSocket URIs from a user-entered base URL such as
  /// `https://10.100.0.1:8443`.
  factory AppConfig.fromServerBaseUrl(
    String rawBaseUrl, {
    bool allowInsecureLocalhost = false,
  }) {
    final parsed = Uri.parse(rawBaseUrl.trim());
    if (!parsed.hasScheme || parsed.host.isEmpty) {
      throw ArgumentError('Invalid server base URL: $rawBaseUrl');
    }

    final restScheme = switch (parsed.scheme.toLowerCase()) {
      'https' || 'wss' => 'https',
      'http' || 'ws' => 'http',
      _ => throw ArgumentError('Unsupported URL scheme: ${parsed.scheme}'),
    };
    final wsScheme = restScheme == 'https' ? 'wss' : 'ws';

    final cleanBase = Uri(
      scheme: restScheme,
      host: parsed.host,
      port: parsed.hasPort ? parsed.port : null,
    );
    final cleanWs = Uri(
      scheme: wsScheme,
      host: parsed.host,
      port: parsed.hasPort ? parsed.port : null,
      path: '/ws/chat',
    );

    final isLoopback = parsed.host == '127.0.0.1' ||
        parsed.host == 'localhost' ||
        parsed.host == '::1';

    return AppConfig(
      wsUri: cleanWs,
      restBaseUri: cleanBase,
      allowInsecureLocalhost:
          allowInsecureLocalhost || (restScheme == 'http' && isLoopback),
    );
  }

  final Uri wsUri;
  final Uri restBaseUri;
  final bool allowInsecureLocalhost;
}

/// Resolves the effective endpoint config from [SecureTokenStore], falling back
/// cleanly to [fallback] when unset or blank.
Future<AppConfig> resolveAppConfig(
  SecureTokenStore tokenStore,
  AppConfig fallback,
) async {
  final savedUrl = await tokenStore.readServerBaseUrl();
  if (savedUrl == null || savedUrl.trim().isEmpty) {
    return fallback;
  }
  return AppConfig.fromServerBaseUrl(
    savedUrl,
    allowInsecureLocalhost: fallback.allowInsecureLocalhost,
  );
}

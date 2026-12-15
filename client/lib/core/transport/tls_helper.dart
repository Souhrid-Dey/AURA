import 'dart:convert';
import 'dart:io';

/// Raised when TLS CA pinning or opt-in mTLS credentials are missing/invalid.
class TlsConfigurationException implements Exception {
  TlsConfigurationException(this.message);
  final String message;

  @override
  String toString() => 'TlsConfigurationException: $message';
}

bool _isLoopbackHost(String? host) {
  if (host == null || host.trim().isEmpty) return true;
  final h = host.trim().toLowerCase();
  return h == '127.0.0.1' || h == 'localhost' || h == '::1';
}

/// Builds an `HttpClient` pinned exclusively to [caPem] for non-loopback hosts,
/// with optional mTLS client certificate + key bytes.
HttpClient buildPinnedHttpClient(
  String? caPem, {
  String? targetHost,
  String? clientCertPem,
  String? clientKeyPem,
}) {
  final hasCa = caPem != null && caPem.trim().isNotEmpty;
  if (!hasCa && !_isLoopbackHost(targetHost)) {
    throw TlsConfigurationException(
      'A Pinned Private CA PEM is required before connecting to $targetHost.',
    );
  }

  final hasClientCert =
      clientCertPem != null && clientCertPem.trim().isNotEmpty;
  final hasClientKey = clientKeyPem != null && clientKeyPem.trim().isNotEmpty;

  if (!hasCa && !hasClientCert) {
    return HttpClient();
  }

  final context = SecurityContext(withTrustedRoots: !hasCa);
  if (hasCa) {
    try {
      context.setTrustedCertificatesBytes(utf8.encode(caPem));
    } catch (err) {
      throw TlsConfigurationException('Invalid CA certificate PEM format: $err');
    }
  }

  if (hasClientCert && hasClientKey) {
    try {
      context.useCertificateChainBytes(utf8.encode(clientCertPem));
      context.usePrivateKeyBytes(utf8.encode(clientKeyPem));
    } catch (err) {
      throw TlsConfigurationException('Invalid mTLS client cert/key PEM: $err');
    }
  } else if (hasClientCert != hasClientKey) {
    throw TlsConfigurationException(
      'Both client certificate PEM and private key PEM must be provided for mTLS.',
    );
  }

  return HttpClient(context: context);
}

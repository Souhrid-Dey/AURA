import 'dart:convert';
import 'dart:io';

/// Builds an `HttpClient` pinned exclusively to [caPem] when provided.
HttpClient buildPinnedHttpClient(String? caPem) {
  if (caPem != null && caPem.trim().isNotEmpty) {
    final context = SecurityContext(withTrustedRoots: false);
    context.setTrustedCertificatesBytes(utf8.encode(caPem));
    return HttpClient(context: context);
  }
  return HttpClient();
}

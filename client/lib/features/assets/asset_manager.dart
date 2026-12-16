import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:flutter/services.dart' show rootBundle;
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

class AssetIntegrityException implements Exception {
  AssetIntegrityException(this.message);
  final String message;

  @override
  String toString() => 'AssetIntegrityException: $message';
}

class RuntimeAssets {
  const RuntimeAssets({
    required this.sileroVadPath,
    required this.moonshineDir,
    required this.piperDir,
    required this.sentimentModelPath,
    required this.sentimentVocabPath,
  });

  final String sileroVadPath;
  final String moonshineDir;
  final String piperDir;
  final String sentimentModelPath;
  final String sentimentVocabPath;
}

class _ManifestEntry {
  const _ManifestEntry({
    required this.id,
    required this.profile,
    required this.relPath,
    required this.url,
    required this.sha256,
  });

  final String id;
  final String profile;
  final String relPath;
  final String url;
  final String sha256;

  factory _ManifestEntry.fromJson(Map<String, dynamic> json) => _ManifestEntry(
        id: json['id'] as String,
        profile: (json['profile'] as String? ?? 'default').trim(),
        relPath: json['rel_path'] as String,
        url: json['url'] as String,
        sha256: (json['sha256'] as String? ?? '').trim().toLowerCase(),
      );
}

class _DigestSink implements Sink<Digest> {
  Digest? value;

  @override
  void add(Digest data) => value = data;

  @override
  void close() {}
}

/// Downloads, SHA-256 verifies, and caches external ONNX voice/sentiment models
/// inside the app's local storage directory (outside Git and OneDrive).
class RuntimeAssetManager {
  RuntimeAssetManager({
    Directory? baseDir,
    String? manifestJson,
    http.Client? httpClient,
    this.maxRetries = 3,
    this.retryDelay = const Duration(seconds: 2),
    this.chunkTimeout = const Duration(seconds: 30),
  })  : _baseDirOverride = baseDir,
        _manifestJsonOverride = manifestJson,
        _httpClient = httpClient ?? http.Client();

  final Directory? _baseDirOverride;
  final String? _manifestJsonOverride;
  final http.Client _httpClient;
  final int maxRetries;
  final Duration retryDelay;
  final Duration chunkTimeout;

  Future<Directory> _resolveBaseDir() async {
    if (_baseDirOverride != null) return _baseDirOverride;
    final docs = await getApplicationDocumentsDirectory();
    return Directory('${docs.path}${Platform.pathSeparator}aura_models');
  }

  Future<List<_ManifestEntry>> _loadManifest() async {
    final raw = _manifestJsonOverride ??
        await rootBundle.loadString('assets/asset_manifest.json');
    final decoded = jsonDecode(raw) as Map<String, dynamic>;
    final list = decoded['assets'] as List<dynamic>;
    return list
        .cast<Map<String, dynamic>>()
        .map(_ManifestEntry.fromJson)
        .toList();
  }

  File _targetFile(Directory baseDir, String relPath) {
    final normalized = relPath.replaceAll('/', Platform.pathSeparator);
    return File('${baseDir.path}${Platform.pathSeparator}$normalized');
  }

  Future<List<String>> availableProfiles() async {
    final entries = await _loadManifest();
    final seen = <String>{};
    final out = <String>[];
    for (final entry in entries) {
      if (seen.add(entry.profile)) {
        out.add(entry.profile);
      }
    }
    return out;
  }

  Future<bool> checkStatus({String profile = 'default'}) async {
    final baseDir = await _resolveBaseDir();
    final entries = (await _loadManifest())
        .where((e) => e.profile == profile)
        .toList(growable: false);
    if (entries.isEmpty) return false;
    for (final entry in entries) {
      final f = _targetFile(baseDir, entry.relPath);
      if (!await f.exists() || await f.length() <= 0) {
        return false;
      }
    }
    return true;
  }

  Future<void> ensureOptionalProfile(
    String profile, {
    void Function(double progress)? onProgress,
  }) async {
    final baseDir = await _resolveBaseDir();
    final entries = (await _loadManifest())
        .where((e) => e.profile == profile)
        .toList(growable: false);
    for (var i = 0; i < entries.length; i++) {
      final entry = entries[i];
      final target = _targetFile(baseDir, entry.relPath);
      if (!await target.exists()) {
        await _downloadAndVerify(entry, target);
      }
      onProgress?.call((i + 1) / entries.length);
    }
  }

  Future<RuntimeAssets> ensureAssetsReady({
    void Function(double progress)? onProgress,
  }) async {
    final baseDir = await _resolveBaseDir();
    final entries = (await _loadManifest())
        .where((e) => e.profile == 'default')
        .toList(growable: false);

    for (var i = 0; i < entries.length; i++) {
      final entry = entries[i];
      final target = _targetFile(baseDir, entry.relPath);
      if (!await target.exists()) {
        await _downloadAndVerify(entry, target);
      }
      onProgress?.call((i + 1) / entries.length);
    }

    String pathFor(String id) {
      final match = entries.firstWhere((e) => e.id == id);
      return _targetFile(baseDir, match.relPath).path;
    }

    final moonshinePre = File(pathFor('moonshine_preprocess'));
    final piperModel = File(pathFor('piper_model'));

    return RuntimeAssets(
      sileroVadPath: pathFor('silero_vad'),
      moonshineDir: moonshinePre.parent.path,
      piperDir: piperModel.parent.path,
      sentimentModelPath: pathFor('sentiment_model'),
      sentimentVocabPath: pathFor('sentiment_vocab'),
    );
  }

  Future<void> _downloadAndVerify(_ManifestEntry entry, File target) async {
    await target.parent.create(recursive: true);
    final tmp = File('${target.path}.tmp');
    Object? lastError;

    for (var attempt = 0; attempt <= maxRetries; attempt++) {
      IOSink? fileSink;
      try {
        if (await tmp.exists()) {
          await tmp.delete();
        }
        final request = http.Request('GET', Uri.parse(entry.url));
        final streamed = await _httpClient.send(request).timeout(chunkTimeout);
        if (streamed.statusCode != HttpStatus.ok) {
          throw AssetIntegrityException(
            'HTTP ${streamed.statusCode} downloading ${entry.id}',
          );
        }

        final digestSink = _DigestSink();
        final hashSink = sha256.startChunkedConversion(digestSink);
        fileSink = tmp.openWrite(mode: FileMode.writeOnly);

        await for (final chunk in streamed.stream.timeout(chunkTimeout)) {
          hashSink.add(chunk);
          fileSink.add(chunk);
        }
        hashSink.close();
        await fileSink.flush();
        await fileSink.close();
        fileSink = null;

        if (entry.sha256.isNotEmpty) {
          final actual = (digestSink.value?.toString() ?? '').toLowerCase();
          if (actual != entry.sha256) {
            throw AssetIntegrityException(
              'SHA-256 mismatch for ${entry.id}: expected ${entry.sha256}, got $actual',
            );
          }
        }
        if (await target.exists()) {
          await target.delete();
        }
        await tmp.rename(target.path);
        return;
      } catch (err) {
        lastError = err;
        try {
          await fileSink?.close();
        } catch (_) {}
        if (await tmp.exists()) {
          await tmp.delete();
        }
        final isIntegrityMismatch =
            err is AssetIntegrityException && err.message.contains('SHA-256 mismatch');
        if (isIntegrityMismatch || attempt >= maxRetries) {
          rethrow;
        }
        await Future<void>.delayed(retryDelay * (attempt + 1));
      }
    }

    throw lastError ?? AssetIntegrityException('Failed to download ${entry.id}');
  }
}

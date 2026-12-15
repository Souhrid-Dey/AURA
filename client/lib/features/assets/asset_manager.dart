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

/// Downloads, SHA-256 verifies, and caches external ONNX voice/sentiment models
/// inside the app's local storage directory (outside Git and OneDrive).
class RuntimeAssetManager {
  RuntimeAssetManager({
    Directory? baseDir,
    String? manifestJson,
    http.Client? httpClient,
  })  : _baseDirOverride = baseDir,
        _manifestJsonOverride = manifestJson,
        _httpClient = httpClient ?? http.Client();

  final Directory? _baseDirOverride;
  final String? _manifestJsonOverride;
  final http.Client _httpClient;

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
      if (!await _targetFile(baseDir, entry.relPath).exists()) {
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
    try {
      final resp = await _httpClient.get(Uri.parse(entry.url));
      if (resp.statusCode != HttpStatus.ok) {
        throw AssetIntegrityException(
          'HTTP ${resp.statusCode} downloading ${entry.id}',
        );
      }
      final bytes = resp.bodyBytes;
      if (entry.sha256.isNotEmpty) {
        final actual = sha256.convert(bytes).toString().toLowerCase();
        if (actual != entry.sha256) {
          throw AssetIntegrityException(
            'SHA-256 mismatch for ${entry.id}: expected ${entry.sha256}, got $actual',
          );
        }
      }
      await tmp.writeAsBytes(bytes, flush: true);
      if (await target.exists()) {
        await target.delete();
      }
      await tmp.rename(target.path);
    } finally {
      if (await tmp.exists()) {
        await tmp.delete();
      }
    }
  }
}

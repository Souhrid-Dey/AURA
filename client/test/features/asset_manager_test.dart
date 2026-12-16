import 'dart:convert';
import 'dart:io';

import 'package:aura_client/features/assets/asset_manager.dart';
import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('RuntimeAssetManager downloads, verifies SHA-256, and rejects tampering', () async {
    final tmpDir = await Directory.systemTemp.createTemp('aura_assets_test_');
    addTearDown(() async => tmpDir.delete(recursive: true));

    final goodBytes = utf8.encode('valid-onnx-bytes');
    final goodHash = sha256.convert(goodBytes).toString();
    final manifestJson = jsonEncode({
      'assets': [
        {
          'id': 'silero_vad',
          'rel_path': 'vad/silero_vad.onnx',
          'url': 'https://example.org/silero_vad.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_preprocess',
          'rel_path': 'moonshine/preprocess.onnx',
          'url': 'https://example.org/preprocess.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_encode',
          'rel_path': 'moonshine/encode.int8.onnx',
          'url': 'https://example.org/encode.int8.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_cached',
          'rel_path': 'moonshine/cached_decode.int8.onnx',
          'url': 'https://example.org/cached_decode.int8.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_uncached',
          'rel_path': 'moonshine/uncached_decode.int8.onnx',
          'url': 'https://example.org/uncached_decode.int8.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_tokens',
          'rel_path': 'moonshine/tokens.txt',
          'url': 'https://example.org/tokens.txt',
          'sha256': goodHash,
        },
        {
          'id': 'piper_model',
          'rel_path': 'piper/model.onnx',
          'url': 'https://example.org/model.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'piper_tokens',
          'rel_path': 'piper/tokens.txt',
          'url': 'https://example.org/piper_tokens.txt',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_model',
          'rel_path': 'sentiment/model_quantized.onnx',
          'url': 'https://example.org/model_quantized.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_vocab',
          'rel_path': 'sentiment/vocab.txt',
          'url': 'https://example.org/vocab.txt',
          'sha256': goodHash,
        },
      ],
    });

    final okClient = MockClient(
      (req) async => http.Response.bytes(goodBytes, 200),
    );
    final manager = RuntimeAssetManager(
      baseDir: tmpDir,
      manifestJson: manifestJson,
      httpClient: okClient,
    );

    expect(await manager.checkStatus(), false);
    final assets = await manager.ensureAssetsReady();
    expect(await manager.checkStatus(), true);
    expect(File(assets.sileroVadPath).existsSync(), true);
    expect(File(assets.sentimentModelPath).existsSync(), true);

    // Tampered download must fail and leave no partial/corrupt file
    final badDir = await Directory.systemTemp.createTemp('aura_assets_bad_');
    addTearDown(() async => badDir.delete(recursive: true));
    final badClient = MockClient(
      (req) async => http.Response.bytes(utf8.encode('TAMPERED!'), 200),
    );
    final badManager = RuntimeAssetManager(
      baseDir: badDir,
      manifestJson: manifestJson,
      httpClient: badClient,
    );
    await expectLater(
      badManager.ensureAssetsReady(),
      throwsA(isA<AssetIntegrityException>()),
    );
    expect(File('${badDir.path}/vad/silero_vad.onnx').existsSync(), false);
    expect(File('${badDir.path}/vad/silero_vad.onnx.tmp').existsSync(), false);
  });

  test('RuntimeAssetManager keeps optional kokoro profile opt-in', () async {
    final tmpDir = await Directory.systemTemp.createTemp('aura_assets_opt_');
    addTearDown(() async => tmpDir.delete(recursive: true));

    final goodBytes = utf8.encode('valid-onnx-bytes');
    final goodHash = sha256.convert(goodBytes).toString();
    final manifestJson = jsonEncode({
      'assets': [
        {
          'id': 'silero_vad',
          'rel_path': 'vad/silero_vad.onnx',
          'url': 'https://example.org/silero_vad.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_preprocess',
          'rel_path': 'moonshine/preprocess.onnx',
          'url': 'https://example.org/preprocess.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'piper_model',
          'rel_path': 'piper/model.onnx',
          'url': 'https://example.org/model.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_model',
          'rel_path': 'sentiment/model_quantized.onnx',
          'url': 'https://example.org/model_quantized.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_vocab',
          'rel_path': 'sentiment/vocab.txt',
          'url': 'https://example.org/vocab.txt',
          'sha256': goodHash,
        },
        {
          'id': 'kokoro_bundle',
          'profile': 'kokoro',
          'rel_path': 'kokoro/kokoro-int8-en-v0_19.tar.bz2',
          'url': 'https://example.org/kokoro.tar.bz2',
          'sha256': goodHash,
        },
      ],
    });

    final downloadedUrls = <String>[];
    final client = MockClient((req) async {
      downloadedUrls.add(req.url.toString());
      return http.Response.bytes(goodBytes, 200);
    });
    final manager = RuntimeAssetManager(
      baseDir: tmpDir,
      manifestJson: manifestJson,
      httpClient: client,
    );

    expect(await manager.availableProfiles(), containsAll(['default', 'kokoro']));
    await manager.ensureAssetsReady();
    expect(await manager.checkStatus(), true);
    expect(downloadedUrls.any((u) => u.contains('kokoro')), false);
    expect(await manager.checkStatus(profile: 'kokoro'), false);

    await manager.ensureOptionalProfile('kokoro');
    expect(await manager.checkStatus(profile: 'kokoro'), true);
    expect(downloadedUrls.any((u) => u.contains('kokoro')), true);
  });

  test('RuntimeAssetManager streams chunks, retries transient errors, and verifies SHA-256 on disk', () async {
    final tmpDir = await Directory.systemTemp.createTemp('aura_assets_stream_');
    addTearDown(() async => tmpDir.delete(recursive: true));

    final part1 = utf8.encode('chunk-one-');
    final part2 = utf8.encode('chunk-two');
    final allBytes = <int>[...part1, ...part2];
    final goodHash = sha256.convert(allBytes).toString();
    final manifestJson = jsonEncode({
      'assets': [
        {
          'id': 'silero_vad',
          'rel_path': 'vad/silero_vad.onnx',
          'url': 'https://example.org/silero_vad.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'moonshine_preprocess',
          'rel_path': 'moonshine/preprocess.onnx',
          'url': 'https://example.org/preprocess.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'piper_model',
          'rel_path': 'piper/model.onnx',
          'url': 'https://example.org/model.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_model',
          'rel_path': 'sentiment/model_quantized.onnx',
          'url': 'https://example.org/model_quantized.onnx',
          'sha256': goodHash,
        },
        {
          'id': 'sentiment_vocab',
          'rel_path': 'sentiment/vocab.txt',
          'url': 'https://example.org/vocab.txt',
          'sha256': goodHash,
        },
      ],
    });

    var vadAttempts = 0;
    final retryStreamClient = MockClient.streaming((req, bodyStream) async {
      if (req.url.path.contains('silero_vad') && vadAttempts == 0) {
        vadAttempts++;
        return http.StreamedResponse(const Stream.empty(), 503);
      }
      vadAttempts++;
      final stream = Stream<List<int>>.fromIterable([part1, part2]);
      return http.StreamedResponse(stream, 200);
    });

    final manager = RuntimeAssetManager(
      baseDir: tmpDir,
      manifestJson: manifestJson,
      httpClient: retryStreamClient,
      maxRetries: 2,
      retryDelay: const Duration(milliseconds: 5),
    );

    final assets = await manager.ensureAssetsReady();
    expect(File(assets.sileroVadPath).readAsBytesSync(), allBytes);
    expect(vadAttempts, greaterThanOrEqualTo(2));
  });
}

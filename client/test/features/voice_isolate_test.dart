import 'dart:io';
import 'dart:isolate';
import 'dart:typed_data';

import 'package:aura_client/features/assets/asset_manager.dart';
import 'package:aura_client/features/voice/audio_player.dart';
import 'package:aura_client/features/voice/voice_isolate.dart';
import 'package:flutter_test/flutter_test.dart';

void _blockingTtsWorker(Map<String, Object> initArgs) {
  final replyPort = initArgs['replyPort']! as SendPort;
  final rx = ReceivePort();
  replyPort.send(<String, dynamic>{
    'type': 'ready',
    'sendPort': rx.sendPort,
    'sampleRate': 22050,
  });

  rx.listen((dynamic rawCmd) {
    if (rawCmd is! Map<String, dynamic>) return;
    switch (rawCmd['cmd'] as String?) {
      case 'tts':
        sleep(const Duration(milliseconds: 250));
        replyPort.send(<String, dynamic>{
          'type': 'tts_audio',
          'id': rawCmd['id'] as int,
          'samples': Float32List.fromList([0.05, -0.05]),
        });
      case 'shutdown':
        rx.close();
    }
  });
}

void _fastSttWorker(Map<String, Object> initArgs) {
  final replyPort = initArgs['replyPort']! as SendPort;
  final rx = ReceivePort();
  replyPort.send(<String, dynamic>{
    'type': 'ready',
    'sendPort': rx.sendPort,
  });

  rx.listen((dynamic rawCmd) {
    if (rawCmd is! Map<String, dynamic>) return;
    switch (rawCmd['cmd'] as String?) {
      case 'reset_vad':
        replyPort.send(<String, dynamic>{
          'type': 'transcript',
          'text': 'vad_ready',
        });
      case 'shutdown':
        rx.close();
    }
  });
}

class _NoopSink implements PcmAudioSink {
  @override
  void init(int sampleRate) {}

  @override
  void pushFloat32(Float32List samples) {}

  @override
  void stopAndFlush() {}

  @override
  void dispose() {}
}

void main() {
  test('VoiceEngineController separates STT/VAD and TTS into dual non-blocking isolates', () async {
    final assets = RuntimeAssets(
      sileroVadPath: 'silero_vad.onnx',
      moonshineDir: 'moonshine',
      piperDir: 'piper',
      sentimentModelPath: 'sentiment.onnx',
      sentimentVocabPath: 'vocab.txt',
    );
    final controller = VoiceEngineController(
      assets: assets,
      audioSink: _NoopSink(),
      sttWorkerEntry: _fastSttWorker,
      ttsWorkerEntry: _blockingTtsWorker,
    );

    await controller.init();
    expect(controller.hasDualIsolates, isTrue);

    // Start slow synthesis on the TTS isolate
    final ttsFuture = controller.enqueueSentence('Blocking TTS synthesis work');
    await Future<void>.delayed(const Duration(milliseconds: 25));

    // STT isolate must respond cleanly in < 120ms while TTS isolate sleeps 250ms
    final vadAckFuture = controller.transcripts.first.timeout(
      const Duration(milliseconds: 120),
    );
    controller.resetVadForTest();
    expect(await vadAckFuture, 'vad_ready');

    await ttsFuture;
    await controller.dispose();
  });

  test('VoiceEngineController computes pure-Dart Mic VU RMS normalized 0..1', () {
    expect(VoiceEngineController.computeRmsNormalized(Float32List(0)), 0.0);
    expect(
      VoiceEngineController.computeRmsNormalized(Float32List.fromList([0.0, 0.0])),
      0.0,
    );
    final level = VoiceEngineController.computeRmsNormalized(
      Float32List.fromList([0.5, -0.5, 0.5, -0.5]),
    );
    expect(level, greaterThan(0.4));
    expect(level, lessThanOrEqualTo(1.0));
  });
}

import 'dart:async';
import 'dart:typed_data';

import 'package:aura_client/features/voice/audio_player.dart';
import 'package:flutter_test/flutter_test.dart';

class _FakeAudioSink implements PcmAudioSink {
  int? initializedRate;
  final pushedChunks = <Float32List>[];
  bool uninitialized = false;

  @override
  void init(int sampleRate) {
    initializedRate = sampleRate;
  }

  @override
  void pushFloat32(Float32List samples) {
    pushedChunks.add(samples);
  }

  @override
  void stopAndFlush() {
    uninitialized = true;
  }

  @override
  void dispose() {
    uninitialized = true;
  }
}

void main() {
  test('QueuedAudioPlayer plays PCM buffers in FIFO order and stops cleanly', () async {
    final sink = _FakeAudioSink();
    final player = QueuedAudioPlayer(sink: sink);
    player.init(22050);
    expect(sink.initializedRate, 22050);

    final firstGate = Completer<void>();
    final playbackEvents = <String>[];

    unawaited(player.enqueue(() async {
      await firstGate.future;
      playbackEvents.add('first');
      return Float32List.fromList([0.1, 0.2]);
    }));

    unawaited(player.enqueue(() async {
      playbackEvents.add('second');
      return Float32List.fromList([0.3, 0.4]);
    }));

    // Stop while first is still synthesizing -> second must NEVER run
    await player.stopAndFlush();
    firstGate.complete();
    await Future<void>.delayed(const Duration(milliseconds: 30));

    expect(sink.uninitialized, true);
    expect(playbackEvents.contains('second'), false);
    expect(sink.pushedChunks, isEmpty);

    // Enqueue fresh item after flush works normally
    await player.enqueue(() async => Float32List.fromList([0.5]));
    expect(sink.pushedChunks.length, 1);
    expect(sink.pushedChunks.first, Float32List.fromList([0.5]));
  });

  test('QueuedAudioPlayer emits timed RMS ttsLevel bins and resets cleanly on stopAndFlush', () async {
    final sink = _FakeAudioSink();
    final player = QueuedAudioPlayer(
      sink: sink,
      envelopeInterval: const Duration(milliseconds: 10),
    );
    addTearDown(player.dispose);
    player.init(22050);

    final levels = <double>[];
    final speakingStates = <bool>[];
    final subLevel = player.ttsLevel.listen(levels.add);
    final subPlay = player.isPlayingStream.listen(speakingStates.add);
    addTearDown(() async {
      await subLevel.cancel();
      await subPlay.cancel();
    });

    // 2205 samples = 100 ms @ 22050 Hz -> multiple RMS bins > 0.3
    final samples = Float32List(2205);
    for (var i = 0; i < samples.length; i++) {
      samples[i] = 0.6;
    }

    await player.enqueue(() async => samples);
    expect(levels.any((v) => v > 0.3), true);
    expect(levels.last, 0.0);
    expect(speakingStates, containsAllInOrder([true, false]));

    // Long clip interrupted mid-playback resets ttsLevel to 0.0 without pending timers
    final longSamples = Float32List(22050);
    for (var i = 0; i < longSamples.length; i++) {
      longSamples[i] = 0.5;
    }
    final unawaitedPlay = player.enqueue(() async => longSamples);
    await Future<void>.delayed(const Duration(milliseconds: 25));
    await player.stopAndFlush();
    await unawaitedPlay;
    expect(levels.last, 0.0);
  });
}

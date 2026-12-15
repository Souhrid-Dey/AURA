import 'dart:async';
import 'dart:collection';

import 'package:flutter/foundation.dart';
import 'package:mp_audio_stream/mp_audio_stream.dart';

/// Abstract sink for mono Float32 PCM audio playback.
abstract class PcmAudioSink {
  void init(int sampleRate);
  void pushFloat32(Float32List samples);
  void stopAndFlush();
  void dispose();
}

/// Real gapless PCM audio sink backed by `mp_audio_stream`.
class MpAudioStreamPlayer implements PcmAudioSink {
  MpAudioStreamPlayer({AudioStream? stream}) : _stream = stream ?? getAudioStream();

  final AudioStream _stream;
  int _sampleRate = 22050;
  bool _initialized = false;

  @override
  void init(int sampleRate) {
    _sampleRate = sampleRate;
    if (_initialized) {
      _stream.uninit();
    }
    _stream.init(
      bufferMilliSec: 15000,
      waitingBufferMilliSec: 50,
      channels: 1,
      sampleRate: sampleRate,
    );
    _stream.resume();
    _initialized = true;
  }

  @override
  void pushFloat32(Float32List samples) {
    if (samples.isEmpty) {
      return;
    }
    if (!_initialized) {
      init(_sampleRate);
    }
    _stream.push(samples);
  }

  @override
  void stopAndFlush() {
    if (_initialized) {
      _stream.uninit();
      _initialized = false;
    }
  }

  @override
  void dispose() {
    stopAndFlush();
  }
}

class _QueuedSynthJob {
  _QueuedSynthJob(this.synthesize) : done = Completer<void>();

  final Future<Float32List> Function() synthesize;
  final Completer<void> done;
}

/// FIFO sentence-synthesis & playback queue with instant generation-guarded flush.
class QueuedAudioPlayer {
  QueuedAudioPlayer({
    required PcmAudioSink sink,
    VoidCallback? onPlaybackStateChanged,
  })  : _audioSink = sink,
        _playbackCallback = onPlaybackStateChanged;

  final PcmAudioSink _audioSink;
  final VoidCallback? _playbackCallback;

  final Queue<_QueuedSynthJob> _queue = Queue<_QueuedSynthJob>();
  int _sampleRate = 22050;
  int _generation = 0;
  bool _processing = false;
  bool _isPlaying = false;
  bool _needsInit = true;

  bool get isPlaying => _isPlaying;

  void init(int sampleRate) {
    _sampleRate = sampleRate;
    _audioSink.init(sampleRate);
    _needsInit = false;
  }

  Future<void> enqueue(Future<Float32List> Function() synthesize) {
    final job = _QueuedSynthJob(synthesize);
    _queue.addLast(job);
    if (!_processing) {
      unawaited(_drainQueue());
    }
    return job.done.future;
  }

  Future<void> _drainQueue() async {
    if (_processing) {
      return;
    }
    _processing = true;
    _setPlaying(true);

    try {
      while (_queue.isNotEmpty) {
        final job = _queue.removeFirst();
        final genAtStart = _generation;
        try {
          final samples = await job.synthesize();
          if (genAtStart == _generation && samples.isNotEmpty) {
            if (_needsInit) {
              _audioSink.init(_sampleRate);
              _needsInit = false;
            }
            _audioSink.pushFloat32(samples);
          }
        } catch (err, st) {
          if (!job.done.isCompleted) {
            job.done.completeError(err, st);
          }
          continue;
        }
        if (!job.done.isCompleted) {
          job.done.complete();
        }
      }
    } finally {
      _processing = false;
      if (_queue.isEmpty) {
        _setPlaying(false);
      }
    }
  }

  Future<void> stopAndFlush() async {
    _generation++;
    while (_queue.isNotEmpty) {
      final job = _queue.removeFirst();
      if (!job.done.isCompleted) {
        job.done.complete();
      }
    }
    _audioSink.stopAndFlush();
    _needsInit = true;
    _setPlaying(false);
  }

  void _setPlaying(bool value) {
    if (_isPlaying != value) {
      _isPlaying = value;
      _playbackCallback?.call();
    }
  }

  void dispose() {
    unawaited(stopAndFlush());
    _audioSink.dispose();
  }
}

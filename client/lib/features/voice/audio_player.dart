import 'dart:async';
import 'dart:collection';
import 'dart:math' as math;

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
    this.envelopeInterval = const Duration(milliseconds: 30),
  })  : _audioSink = sink,
        _playbackCallback = onPlaybackStateChanged;

  final PcmAudioSink _audioSink;
  final VoidCallback? _playbackCallback;
  final Duration envelopeInterval;

  final Queue<_QueuedSynthJob> _queue = Queue<_QueuedSynthJob>();
  final _ttsLevelController = StreamController<double>.broadcast();
  final _isPlayingController = StreamController<bool>.broadcast();
  int _sampleRate = 22050;
  int _generation = 0;
  bool _processing = false;
  bool _isPlaying = false;
  bool _needsInit = true;
  bool _disposed = false;
  Timer? _activeEnvelopeTimer;
  Completer<void>? _activeEnvelopeCompleter;

  bool get isPlaying => _isPlaying;
  Stream<double> get ttsLevel => _ttsLevelController.stream;
  Stream<bool> get isPlayingStream => _isPlayingController.stream;

  /// Computes normalized RMS amplitude in `[0.0, 1.0]` over `[start, end)`.
  static double computeNormalizedRms(Float32List samples, int start, int end) {
    final safeStart = start.clamp(0, samples.length);
    final safeEnd = end.clamp(safeStart, samples.length);
    final count = safeEnd - safeStart;
    if (count <= 0) return 0.0;
    var sumSq = 0.0;
    for (var i = safeStart; i < safeEnd; i++) {
      final s = samples[i];
      sumSq += s * s;
    }
    final rms = math.sqrt(sumSq / count);
    return (rms * 1.4).clamp(0.0, 1.0).toDouble();
  }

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
            await _emitEnvelope(samples, genAtStart);
          }
        } catch (err, st) {
          if (_queue.isEmpty) {
            _setPlaying(false);
          }
          if (!job.done.isCompleted) {
            job.done.completeError(err, st);
          }
          continue;
        }
        if (_queue.isEmpty) {
          _setPlaying(false);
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

  Future<void> _emitEnvelope(Float32List samples, int genAtStart) async {
    if (_disposed || genAtStart != _generation || samples.isEmpty) return;
    final totalMs = (samples.length * 1000 / math.max(1, _sampleRate)).round();
    if (totalMs < 5) {
      _emitTtsLevel(computeNormalizedRms(samples, 0, samples.length));
      return;
    }

    final stepMs = math.max(1, envelopeInterval.inMilliseconds);
    final binSamples = math.max(1, (_sampleRate * stepMs / 1000).round());
    for (var offset = 0; offset < samples.length; offset += binSamples) {
      if (_disposed || genAtStart != _generation) break;
      final end = math.min(offset + binSamples, samples.length);
      _emitTtsLevel(computeNormalizedRms(samples, offset, end));
      await _waitInterval(stepMs);
    }
  }

  Future<void> _waitInterval(int stepMs) {
    final completer = Completer<void>();
    _activeEnvelopeCompleter = completer;
    _activeEnvelopeTimer = Timer(Duration(milliseconds: stepMs), () {
      if (!completer.isCompleted) {
        completer.complete();
      }
      _activeEnvelopeTimer = null;
      if (identical(_activeEnvelopeCompleter, completer)) {
        _activeEnvelopeCompleter = null;
      }
    });
    return completer.future;
  }

  void _cancelEnvelopeWait() {
    _activeEnvelopeTimer?.cancel();
    _activeEnvelopeTimer = null;
    final completer = _activeEnvelopeCompleter;
    _activeEnvelopeCompleter = null;
    if (completer != null && !completer.isCompleted) {
      completer.complete();
    }
  }

  void _emitTtsLevel(double level) {
    if (!_disposed && !_ttsLevelController.isClosed) {
      _ttsLevelController.add(level.clamp(0.0, 1.0).toDouble());
    }
  }

  Future<void> stopAndFlush() async {
    _generation++;
    _cancelEnvelopeWait();
    while (_queue.isNotEmpty) {
      final job = _queue.removeFirst();
      if (!job.done.isCompleted) {
        job.done.complete();
      }
    }
    _audioSink.stopAndFlush();
    _needsInit = true;
    _setPlaying(false);
    if (!_ttsLevelController.isClosed) {
      _ttsLevelController.add(0.0);
    }
  }

  void _setPlaying(bool value) {
    if (!value && !_ttsLevelController.isClosed) {
      _ttsLevelController.add(0.0);
    }
    if (_isPlaying != value) {
      _isPlaying = value;
      if (!_isPlayingController.isClosed) {
        _isPlayingController.add(value);
      }
      _playbackCallback?.call();
    }
  }

  void dispose() {
    if (_disposed) return;
    _disposed = true;
    unawaited(stopAndFlush());
    _audioSink.dispose();
    if (!_ttsLevelController.isClosed) {
      unawaited(_ttsLevelController.close());
    }
    if (!_isPlayingController.isClosed) {
      unawaited(_isPlayingController.close());
    }
  }
}

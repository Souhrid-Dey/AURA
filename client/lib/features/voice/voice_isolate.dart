import 'dart:async';
import 'dart:io';
import 'dart:isolate';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:aura_client/features/assets/asset_manager.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/voice/audio_player.dart';
import 'package:aura_client/features/voice/tts_normalizer.dart';
import 'package:aura_client/features/voice/voice_gating.dart';
import 'package:flutter/foundation.dart' show visibleForTesting;
import 'package:record/record.dart';
import 'package:sherpa_onnx/sherpa_onnx.dart' as sherpa_onnx;

typedef VoiceWorkerEntry = void Function(Map<String, Object> initArgs);

/// Offloads Silero-VAD + Moonshine-tiny-en STT and VITS TTS inference onto
/// separate dedicated background [Isolate]s so TTS synthesis never stalls
/// real-time VAD gating or speech barge-in.
class VoiceEngineController implements VoiceEnginePort {
  VoiceEngineController({
    required RuntimeAssets assets,
    PcmAudioSink? audioSink,
    AudioRecorder? recorder,
    @visibleForTesting VoiceWorkerEntry? sttWorkerEntry,
    @visibleForTesting VoiceWorkerEntry? ttsWorkerEntry,
  })  : _runtimeAssets = assets,
        _activeRecorder = recorder,
        _sttWorkerEntryFn = sttWorkerEntry ?? _sttWorkerEntry,
        _ttsWorkerEntryFn = ttsWorkerEntry ?? _ttsWorkerEntry {
    _gating = VoiceStateMachine(onBargeIn: _handleBargeIn);
    _player = QueuedAudioPlayer(
      sink: audioSink ?? MpAudioStreamPlayer(),
      onPlaybackStateChanged: _handlePlaybackStateChanged,
    );
  }

  final RuntimeAssets _runtimeAssets;
  AudioRecorder? _activeRecorder;
  final VoiceWorkerEntry _sttWorkerEntryFn;
  final VoiceWorkerEntry _ttsWorkerEntryFn;
  late final VoiceStateMachine _gating;
  late final QueuedAudioPlayer _player;

  final _transcriptController = StreamController<String>.broadcast();
  final _micLevelController = StreamController<double>.broadcast();
  final _pendingTts = <int, Completer<Float32List>>{};
  int _nextTtsId = 1;
  DateTime _lastMicLevelEmit = DateTime.fromMillisecondsSinceEpoch(0);

  Isolate? _sttIsolate;
  ReceivePort? _sttRx;
  SendPort? _sttTx;

  Isolate? _ttsIsolate;
  ReceivePort? _ttsRx;
  SendPort? _ttsTx;

  Future<void>? _initFuture;
  bool _disposed = false;

  StreamSubscription<Uint8List>? _micSub;
  bool _vadSpeechWasActive = false;
  double _ttsSpeed = 1.0;

  @override
  Stream<String> get transcripts => _transcriptController.stream;

  @override
  Stream<double> get micLevel => _micLevelController.stream;

  @override
  Stream<double> get ttsLevel => _player.ttsLevel;

  @override
  Stream<bool> get isSpeakingStream => _player.isPlayingStream;

  /// Computes normalized RMS amplitude in `[0.0, 1.0]` in pure Dart for UI VU meters.
  static double computeRmsNormalized(Float32List samples) {
    if (samples.isEmpty) return 0.0;
    var sumSq = 0.0;
    for (var i = 0; i < samples.length; i++) {
      final s = samples[i];
      sumSq += s * s;
    }
    final rms = math.sqrt(sumSq / samples.length);
    return (rms * 1.4).clamp(0.0, 1.0).toDouble();
  }

  @visibleForTesting
  bool get hasDualIsolates => _sttTx != null && _ttsTx != null && _sttTx != _ttsTx;

  @visibleForTesting
  void resetVadForTest() {
    _vadSpeechWasActive = false;
    _sttTx?.send(<String, Object>{'cmd': 'reset_vad'});
  }

  Future<void> init() => _initFuture ??= _spawnWorkers();

  Future<void> _spawnWorkers() async {
    if (_disposed) return;

    final sttRx = ReceivePort();
    _sttRx = sttRx;
    final sttReady = Completer<void>();

    sttRx.listen((dynamic message) {
      if (message is! Map<String, dynamic>) return;
      switch (message['type'] as String?) {
        case 'ready':
          _sttTx = message['sendPort'] as SendPort;
          if (!sttReady.isCompleted) sttReady.complete();
        case 'error':
          final err = message['error'] as String? ?? 'STT worker error';
          if (!sttReady.isCompleted) sttReady.completeError(StateError(err));
        case 'vad_speech':
          final active = message['active'] as bool? ?? false;
          if (active && !_vadSpeechWasActive) {
            _gating.notifyVadSpeechActive();
          }
          _vadSpeechWasActive = active;
        case 'transcript':
          final text = (message['text'] as String? ?? '').trim();
          if (text.isNotEmpty && !_transcriptController.isClosed) {
            _transcriptController.add(text);
          }
      }
    });

    final ttsRx = ReceivePort();
    _ttsRx = ttsRx;
    final ttsReady = Completer<void>();

    ttsRx.listen((dynamic message) {
      if (message is! Map<String, dynamic>) return;
      switch (message['type'] as String?) {
        case 'ready':
          _ttsTx = message['sendPort'] as SendPort;
          final sampleRate = message['sampleRate'] as int? ?? 22050;
          _player.init(sampleRate);
          if (!ttsReady.isCompleted) ttsReady.complete();
        case 'error':
          final err = message['error'] as String? ?? 'TTS worker error';
          if (!ttsReady.isCompleted) ttsReady.completeError(StateError(err));
        case 'tts_audio':
          final id = message['id'] as int;
          final samples = message['samples'] as Float32List? ?? Float32List(0);
          final completer = _pendingTts.remove(id);
          if (completer != null && !completer.isCompleted) {
            completer.complete(samples);
          }
      }
    });

    _sttIsolate = await Isolate.spawn(
      _sttWorkerEntryFn,
      <String, Object>{
        'replyPort': sttRx.sendPort,
        'sileroVadPath': _runtimeAssets.sileroVadPath,
        'moonshineDir': _runtimeAssets.moonshineDir,
      },
      debugName: 'aura_stt_worker',
    );

    _ttsIsolate = await Isolate.spawn(
      _ttsWorkerEntryFn,
      <String, Object>{
        'replyPort': ttsRx.sendPort,
        'piperDir': _runtimeAssets.piperDir,
      },
      debugName: 'aura_tts_worker',
    );

    await Future.wait(<Future<void>>[sttReady.future, ttsReady.future]);
  }

  void _handlePlaybackStateChanged() {
    final nowPlaying = _player.isPlaying;
    final wasPlaying = _gating.ttsPlaying;
    _gating.setTtsPlaying(nowPlaying);

    if (wasPlaying && !nowPlaying && !_gating.headphonesFullDuplex) {
      _vadSpeechWasActive = false;
      _sttTx?.send(<String, Object>{'cmd': 'reset_vad'});
    }
  }

  void _handleBargeIn() {
    unawaited(interrupt());
  }

  @override
  Future<void> startListening() async {
    if (_disposed) return;
    await init();
    final recorder = _activeRecorder ??= AudioRecorder();
    final hasPerm = await recorder.hasPermission();
    if (!hasPerm) {
      throw StateError('Microphone permission denied');
    }

    _gating.setListeningRequested(true);
    await _micSub?.cancel();

    final stream = await recorder.startStream(
      const RecordConfig(
        encoder: AudioEncoder.pcm16bits,
        sampleRate: 16000,
        numChannels: 1,
        echoCancel: true,
        noiseSuppress: true,
        autoGain: true,
      ),
    );

    _micSub = stream.listen((Uint8List bytes) {
      if (_disposed || !_gating.shouldAcceptAudioFrame()) {
        return;
      }
      final samples = _pcm16ToFloat32(bytes);
      if (samples.isNotEmpty) {
        final now = DateTime.now();
        if (!_micLevelController.isClosed &&
            now.difference(_lastMicLevelEmit).inMilliseconds >= 50) {
          _lastMicLevelEmit = now;
          _micLevelController.add(computeRmsNormalized(samples));
        }
        _sttTx?.send(<String, Object>{
          'cmd': 'audio',
          'samples': samples,
        });
      }
    });
  }

  @override
  Future<void> stopListening() async {
    _gating.setListeningRequested(false);
    await _micSub?.cancel();
    _micSub = null;
    if (!_micLevelController.isClosed) {
      _micLevelController.add(0.0);
    }
    final recorder = _activeRecorder;
    if (recorder != null && await recorder.isRecording()) {
      await recorder.stop();
    }
    _vadSpeechWasActive = false;
    _sttTx?.send(<String, Object>{'cmd': 'reset_vad'});
  }

  @override
  Future<void> enqueueSentence(String sentence) async {
    final normalized = normalizeForTts(sentence);
    if (_disposed || normalized.isEmpty) return;
    await init();
    await _player.enqueue(() => _synthesizeInWorker(normalized));
  }

  Future<Float32List> _synthesizeInWorker(String sentence) async {
    if (_disposed || _ttsTx == null) {
      return Float32List(0);
    }
    final id = _nextTtsId++;
    final completer = Completer<Float32List>();
    _pendingTts[id] = completer;
    _ttsTx!.send(<String, Object>{
      'cmd': 'tts',
      'id': id,
      'text': sentence,
      'speed': _ttsSpeed,
    });
    return completer.future;
  }

  @override
  Future<void> setTtsSpeed(double speed) async {
    _ttsSpeed = speed.clamp(0.75, 1.50).toDouble();
  }

  @override
  Future<void> interrupt() async {
    _gating.onManualStop();
    for (final completer in _pendingTts.values) {
      if (!completer.isCompleted) {
        completer.complete(Float32List(0));
      }
    }
    _pendingTts.clear();
    await _player.stopAndFlush();
    _vadSpeechWasActive = false;
    _sttTx?.send(<String, Object>{'cmd': 'reset_vad'});
  }

  @override
  Future<void> setHeadphonesFullDuplex(bool enabled) async {
    _gating.setHeadphonesFullDuplex(enabled);
  }

  @override
  Future<void> dispose() async {
    if (_disposed) return;
    _disposed = true;
    await stopListening();
    await interrupt();
    _player.dispose();
    await _activeRecorder?.dispose();
    _sttTx?.send(<String, Object>{'cmd': 'shutdown'});
    _ttsTx?.send(<String, Object>{'cmd': 'shutdown'});
    _sttIsolate?.kill(priority: Isolate.beforeNextEvent);
    _ttsIsolate?.kill(priority: Isolate.beforeNextEvent);
    _sttIsolate = null;
    _ttsIsolate = null;
    _sttRx?.close();
    _ttsRx?.close();
    _sttRx = null;
    _ttsRx = null;
    await _micLevelController.close();
    await _transcriptController.close();
  }

  static Float32List _pcm16ToFloat32(Uint8List bytes) {
    final sampleCount = bytes.lengthInBytes ~/ 2;
    if (sampleCount == 0) return Float32List(0);
    final bd = ByteData.sublistView(bytes);
    final out = Float32List(sampleCount);
    for (var i = 0; i < sampleCount; i++) {
      out[i] = bd.getInt16(i * 2, Endian.little) / 32768.0;
    }
    return out;
  }
}

void _sttWorkerEntry(Map<String, Object> initArgs) {
  final replyPort = initArgs['replyPort']! as SendPort;
  final sileroVadPath = initArgs['sileroVadPath']! as String;
  final moonshineDir = initArgs['moonshineDir']! as String;

  final workerRx = ReceivePort();
  sherpa_onnx.VoiceActivityDetector? vad;
  sherpa_onnx.OfflineRecognizer? recognizer;

  try {
    sherpa_onnx.initBindings();

    const vadWindowSize = 512;
    vad = sherpa_onnx.VoiceActivityDetector(
      config: sherpa_onnx.VadModelConfig(
        sileroVad: sherpa_onnx.SileroVadModelConfig(
          model: sileroVadPath,
          threshold: 0.5,
          minSilenceDuration: 0.45,
          minSpeechDuration: 0.25,
          windowSize: vadWindowSize,
          maxSpeechDuration: 15.0,
        ),
        sampleRate: 16000,
        numThreads: 1,
        debug: false,
      ),
      bufferSizeInSeconds: 30,
    );

    final sep = Platform.pathSeparator;
    recognizer = sherpa_onnx.OfflineRecognizer(
      sherpa_onnx.OfflineRecognizerConfig(
        model: sherpa_onnx.OfflineModelConfig(
          moonshine: sherpa_onnx.OfflineMoonshineModelConfig(
            preprocessor: '$moonshineDir${sep}preprocess.onnx',
            encoder: '$moonshineDir${sep}encode.int8.onnx',
            uncachedDecoder: '$moonshineDir${sep}uncached_decode.int8.onnx',
            cachedDecoder: '$moonshineDir${sep}cached_decode.int8.onnx',
          ),
          tokens: '$moonshineDir${sep}tokens.txt',
          numThreads: 2,
          debug: false,
        ),
      ),
    );

    replyPort.send(<String, dynamic>{
      'type': 'ready',
      'sendPort': workerRx.sendPort,
    });
  } catch (err) {
    replyPort.send(<String, dynamic>{
      'type': 'error',
      'error': err.toString(),
    });
    workerRx.close();
    return;
  }

  final pendingPcm = <double>[];
  const windowSize = 512;

  workerRx.listen((dynamic rawCmd) {
    if (rawCmd is! Map<String, dynamic>) return;
    switch (rawCmd['cmd'] as String?) {
      case 'audio':
        final samples = rawCmd['samples'] as Float32List?;
        if (samples == null || vad == null || recognizer == null) return;
        try {
          pendingPcm.addAll(samples);

          while (pendingPcm.length >= windowSize) {
            final chunk = Float32List.fromList(pendingPcm.sublist(0, windowSize));
            pendingPcm.removeRange(0, windowSize);
            vad.acceptWaveform(chunk);
            replyPort.send(<String, dynamic>{
              'type': 'vad_speech',
              'active': vad.isDetected(),
            });

            while (!vad.isEmpty()) {
              final segment = vad.front();
              vad.pop();
              final stream = recognizer.createStream();
              try {
                stream.acceptWaveform(samples: segment.samples, sampleRate: 16000);
                recognizer.decode(stream);
                final text = recognizer.getResult(stream).text.trim();
                if (text.isNotEmpty) {
                  replyPort.send(<String, dynamic>{
                    'type': 'transcript',
                    'text': text,
                  });
                }
              } finally {
                stream.free();
              }
            }
          }
        } catch (err) {
          replyPort.send(<String, dynamic>{
            'type': 'error',
            'error': err.toString(),
          });
        }

      case 'reset_vad':
        pendingPcm.clear();
        vad?.clear();

      case 'shutdown':
        vad?.free();
        recognizer?.free();
        workerRx.close();
    }
  });
}

void _ttsWorkerEntry(Map<String, Object> initArgs) {
  final replyPort = initArgs['replyPort']! as SendPort;
  final piperDir = initArgs['piperDir']! as String;

  final workerRx = ReceivePort();
  sherpa_onnx.OfflineTts? tts;

  try {
    sherpa_onnx.initBindings();
    final sep = Platform.pathSeparator;
    final lexiconFile = File('$piperDir${sep}lexicon.txt');
    tts = sherpa_onnx.OfflineTts(
      sherpa_onnx.OfflineTtsConfig(
        model: sherpa_onnx.OfflineTtsModelConfig(
          vits: sherpa_onnx.OfflineTtsVitsModelConfig(
            model: '$piperDir${sep}model.onnx',
            lexicon: lexiconFile.existsSync() ? lexiconFile.path : '',
            tokens: '$piperDir${sep}tokens.txt',
          ),
          numThreads: 2,
          debug: false,
        ),
      ),
    );

    replyPort.send(<String, dynamic>{
      'type': 'ready',
      'sendPort': workerRx.sendPort,
      'sampleRate': tts.sampleRate > 0 ? tts.sampleRate : 22050,
    });
  } catch (err) {
    replyPort.send(<String, dynamic>{
      'type': 'error',
      'error': err.toString(),
    });
    workerRx.close();
    return;
  }

  workerRx.listen((dynamic rawCmd) {
    if (rawCmd is! Map<String, dynamic>) return;
    switch (rawCmd['cmd'] as String?) {
      case 'tts':
        final id = rawCmd['id'] as int;
        final speed = (rawCmd['speed'] as num?)?.toDouble() ?? 1.0;
        final text = (rawCmd['text'] as String? ?? '').trim();
        if (text.isEmpty || tts == null) {
          replyPort.send(<String, dynamic>{
            'type': 'tts_audio',
            'id': id,
            'samples': Float32List(0),
          });
          return;
        }
        try {
          final audio = tts.generate(text: text, sid: 0, speed: speed);
          replyPort.send(<String, dynamic>{
            'type': 'tts_audio',
            'id': id,
            'samples': audio.samples,
          });
        } catch (err) {
          replyPort.send(<String, dynamic>{
            'type': 'tts_audio',
            'id': id,
            'samples': Float32List(0),
            'error': err.toString(),
          });
        }

      case 'shutdown':
        tts?.free();
        workerRx.close();
    }
  });
}

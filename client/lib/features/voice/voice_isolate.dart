import 'dart:async';
import 'dart:io';
import 'dart:isolate';
import 'dart:typed_data';

import 'package:aura_client/features/assets/asset_manager.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/voice/audio_player.dart';
import 'package:aura_client/features/voice/tts_normalizer.dart';
import 'package:aura_client/features/voice/voice_gating.dart';
import 'package:record/record.dart';
import 'package:sherpa_onnx/sherpa_onnx.dart' as sherpa_onnx;

/// Offloads Silero-VAD, Moonshine-tiny-en int8 STT, and VITS TTS inference onto
/// a dedicated background [Isolate], implementing [VoiceEnginePort] for the UI.
class VoiceEngineController implements VoiceEnginePort {
  VoiceEngineController({
    required RuntimeAssets assets,
    PcmAudioSink? audioSink,
    AudioRecorder? recorder,
  })  : _runtimeAssets = assets,
        _recorder = recorder ?? AudioRecorder() {
    _gating = VoiceStateMachine(onBargeIn: _handleBargeIn);
    _player = QueuedAudioPlayer(
      sink: audioSink ?? MpAudioStreamPlayer(),
      onPlaybackStateChanged: _handlePlaybackStateChanged,
    );
  }

  final RuntimeAssets _runtimeAssets;
  final AudioRecorder _recorder;
  late final VoiceStateMachine _gating;
  late final QueuedAudioPlayer _player;

  final _transcriptController = StreamController<String>.broadcast();
  final _pendingTts = <int, Completer<Float32List>>{};
  int _nextTtsId = 1;

  Isolate? _isolate;
  ReceivePort? _mainRx;
  SendPort? _workerTx;
  Future<void>? _initFuture;
  bool _disposed = false;

  StreamSubscription<Uint8List>? _micSub;
  bool _vadSpeechWasActive = false;
  double _ttsSpeed = 1.0;

  @override
  Stream<String> get transcripts => _transcriptController.stream;

  Future<void> init() => _initFuture ??= _spawnWorker();

  Future<void> _spawnWorker() async {
    if (_disposed) return;
    final rx = ReceivePort();
    _mainRx = rx;
    final readyCompleter = Completer<void>();

    rx.listen((dynamic message) {
      if (message is Map<String, dynamic>) {
        final type = message['type'] as String?;
        switch (type) {
          case 'ready':
            _workerTx = message['sendPort'] as SendPort;
            final sampleRate = message['sampleRate'] as int? ?? 22050;
            _player.init(sampleRate);
            if (!readyCompleter.isCompleted) {
              readyCompleter.complete();
            }
          case 'error':
            final err = message['error'] as String? ?? 'Voice worker error';
            if (!readyCompleter.isCompleted) {
              readyCompleter.completeError(StateError(err));
            }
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
          case 'tts_audio':
            final id = message['id'] as int;
            final samples = message['samples'] as Float32List? ?? Float32List(0);
            final completer = _pendingTts.remove(id);
            if (completer != null && !completer.isCompleted) {
              completer.complete(samples);
            }
        }
      }
    });

    _isolate = await Isolate.spawn(
      _voiceWorkerEntry,
      <String, Object>{
        'replyPort': rx.sendPort,
        'sileroVadPath': _runtimeAssets.sileroVadPath,
        'moonshineDir': _runtimeAssets.moonshineDir,
        'piperDir': _runtimeAssets.piperDir,
      },
      debugName: 'aura_voice_worker',
    );

    return readyCompleter.future;
  }

  void _handlePlaybackStateChanged() {
    final nowPlaying = _player.isPlaying;
    final wasPlaying = _gating.ttsPlaying;
    _gating.setTtsPlaying(nowPlaying);

    if (wasPlaying && !nowPlaying && !_gating.headphonesFullDuplex) {
      _vadSpeechWasActive = false;
      _workerTx?.send(<String, Object>{'cmd': 'reset_vad'});
    }
  }

  void _handleBargeIn() {
    unawaited(interrupt());
  }

  @override
  Future<void> startListening() async {
    if (_disposed) return;
    await init();
    final hasPerm = await _recorder.hasPermission();
    if (!hasPerm) {
      throw StateError('Microphone permission denied');
    }

    _gating.setListeningRequested(true);
    await _micSub?.cancel();

    final stream = await _recorder.startStream(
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
        _workerTx?.send(<String, Object>{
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
    if (await _recorder.isRecording()) {
      await _recorder.stop();
    }
    _vadSpeechWasActive = false;
    _workerTx?.send(<String, Object>{'cmd': 'reset_vad'});
  }

  @override
  Future<void> enqueueSentence(String sentence) async {
    final normalized = normalizeForTts(sentence);
    if (_disposed || normalized.isEmpty) return;
    await init();
    await _player.enqueue(() => _synthesizeInWorker(normalized));
  }

  Future<Float32List> _synthesizeInWorker(String sentence) async {
    if (_disposed || _workerTx == null) {
      return Float32List(0);
    }
    final id = _nextTtsId++;
    final completer = Completer<Float32List>();
    _pendingTts[id] = completer;
    _workerTx!.send(<String, Object>{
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
    _workerTx?.send(<String, Object>{'cmd': 'reset_vad'});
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
    await _recorder.dispose();
    _workerTx?.send(<String, Object>{'cmd': 'shutdown'});
    _isolate?.kill(priority: Isolate.beforeNextEvent);
    _isolate = null;
    _mainRx?.close();
    _mainRx = null;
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

void _voiceWorkerEntry(Map<String, Object> initArgs) {
  final replyPort = initArgs['replyPort']! as SendPort;
  final sileroVadPath = initArgs['sileroVadPath']! as String;
  final moonshineDir = initArgs['moonshineDir']! as String;
  final piperDir = initArgs['piperDir']! as String;

  final workerRx = ReceivePort();
  sherpa_onnx.VoiceActivityDetector? vad;
  sherpa_onnx.OfflineRecognizer? recognizer;
  sherpa_onnx.OfflineTts? tts;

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

  final pendingPcm = <double>[];
  const windowSize = 512;

  workerRx.listen((dynamic rawCmd) {
    if (rawCmd is! Map<String, dynamic>) return;
    final cmd = rawCmd['cmd'] as String?;

    switch (cmd) {
      case 'audio':
        final samples = rawCmd['samples'] as Float32List?;
        if (samples == null || vad == null || recognizer == null) return;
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

      case 'reset_vad':
        pendingPcm.clear();
        vad?.clear();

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
        final audio = tts.generate(text: text, sid: 0, speed: speed);
        replyPort.send(<String, dynamic>{
          'type': 'tts_audio',
          'id': id,
          'samples': audio.samples,
        });

      case 'shutdown':
        vad?.free();
        recognizer?.free();
        tts?.free();
        workerRx.close();
    }
  });
}

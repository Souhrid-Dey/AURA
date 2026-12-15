import 'package:flutter/foundation.dart';

/// Option A half-duplex speaker gating & Headphones Full-Duplex state machine.
///
/// In open-speaker mode (`headphonesFullDuplex == false`), microphone capture is
/// automatically gated off while TTS audio is actively playing so loudspeaker
/// audio cannot self-trigger VAD/Moonshine. Users stop playback manually via
/// the Stop button or switch on Headphones Full-Duplex for VAD barge-in.
class VoiceStateMachine {
  VoiceStateMachine({VoidCallback? onBargeIn}) : _bargeInCallback = onBargeIn;

  final VoidCallback? _bargeInCallback;

  bool _listeningRequested = false;
  bool _ttsPlaying = false;
  bool _headphonesFullDuplex = false;

  bool get listeningRequested => _listeningRequested;
  bool get ttsPlaying => _ttsPlaying;
  bool get headphonesFullDuplex => _headphonesFullDuplex;

  bool get micCaptureAllowed =>
      _listeningRequested && (!_ttsPlaying || _headphonesFullDuplex);

  bool get bargeInOnSpeechAllowed => _ttsPlaying && _headphonesFullDuplex;

  void setListeningRequested(bool value) {
    _listeningRequested = value;
  }

  void setTtsPlaying(bool value) {
    _ttsPlaying = value;
  }

  void setHeadphonesFullDuplex(bool value) {
    _headphonesFullDuplex = value;
  }

  /// Returns whether incoming PCM frames from the microphone should be fed
  /// into Silero-VAD.
  bool shouldAcceptAudioFrame() => micCaptureAllowed;

  /// Called by the VAD detector when active speech begins.
  /// Returns true if an active TTS response was barged-in and interrupted.
  bool notifyVadSpeechActive() {
    if (!bargeInOnSpeechAllowed) {
      return false;
    }
    _ttsPlaying = false;
    _bargeInCallback?.call();
    return true;
  }

  /// Called when the user taps the manual Stop / Interrupt button.
  void onManualStop() {
    _ttsPlaying = false;
  }
}

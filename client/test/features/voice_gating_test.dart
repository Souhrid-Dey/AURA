import 'package:aura_client/features/voice/voice_gating.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('Option A open-speaker mode gates mic capture off while TTS plays', () {
    final sm = VoiceStateMachine();
    expect(sm.micCaptureAllowed, false);

    sm.setListeningRequested(true);
    expect(sm.micCaptureAllowed, true);
    expect(sm.bargeInOnSpeechAllowed, false);

    // Assistant begins speaking on open speakers -> mic capture gated off
    sm.setTtsPlaying(true);
    expect(sm.micCaptureAllowed, false);
    expect(sm.bargeInOnSpeechAllowed, false);
    expect(sm.shouldAcceptAudioFrame(), false);

    // Assistant finishes speaking -> mic capture resumes automatically
    sm.setTtsPlaying(false);
    expect(sm.micCaptureAllowed, true);
    expect(sm.shouldAcceptAudioFrame(), true);
  });

  test('Headphones Full-Duplex keeps mic active and triggers barge-in on speech', () {
    var interrupted = false;
    final sm = VoiceStateMachine(onBargeIn: () => interrupted = true);

    sm.setListeningRequested(true);
    sm.setHeadphonesFullDuplex(true);
    sm.setTtsPlaying(true);

    expect(sm.micCaptureAllowed, true);
    expect(sm.bargeInOnSpeechAllowed, true);
    expect(sm.shouldAcceptAudioFrame(), true);

    final didInterrupt = sm.notifyVadSpeechActive();
    expect(didInterrupt, true);
    expect(interrupted, true);
    expect(sm.ttsPlaying, false);
    expect(sm.micCaptureAllowed, true);
  });

  test('Manual Stop button cancels TTS immediately in open-speaker mode', () {
    final sm = VoiceStateMachine();
    sm.setListeningRequested(true);
    sm.setTtsPlaying(true);
    expect(sm.micCaptureAllowed, false);

    // VAD event alone in open-speaker mode does not barge-in
    expect(sm.notifyVadSpeechActive(), false);
    expect(sm.ttsPlaying, true);

    sm.onManualStop();
    expect(sm.ttsPlaying, false);
    expect(sm.micCaptureAllowed, true);
  });
}

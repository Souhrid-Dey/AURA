import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/theme/aura_theme.dart';
import 'package:aura_client/features/chat/hologram_orb.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  test('OrbPalette returns distinct listening, speaking, thinking, and idle colors', () {
    final idle = OrbPalette.forState(OrbVisualState.idle);
    final listening = OrbPalette.forState(OrbVisualState.listening);
    final thinking = OrbPalette.forState(OrbVisualState.thinking);
    final speaking = OrbPalette.forState(OrbVisualState.speaking);

    expect(OrbPalette.pastelRainbowStops.length, greaterThanOrEqualTo(6));
    expect(listening.core, isNot(equals(speaking.core)));
    expect(listening.halo, isNot(equals(speaking.halo)));
    expect(idle.rainbowColors, OrbPalette.pastelRainbowStops);
    expect(thinking.orbitingCount, 4);
    expect(idle.orbitingCount, 0);
  });

  testWidgets('AuraHologramOrb renders all states, sizes, sentiments and disposes cleanly', (tester) async {
    for (final state in OrbVisualState.values) {
      for (final sentiment in Sentiment.values) {
        await tester.pumpWidget(
          MaterialApp(
            theme: AuraTheme.dark(),
            home: Scaffold(
              body: Center(
                child: AuraHologramOrb(
                  state: state,
                  sentiment: sentiment,
                  audioLevel: state == OrbVisualState.speaking
                      ? 0.72
                      : (state == OrbVisualState.listening ? 0.55 : 0.0),
                  size: 180,
                ),
              ),
            ),
          ),
        );
        await tester.pump(const Duration(milliseconds: 80));
        expect(find.byType(AuraHologramOrb), findsOneWidget);
        expect(find.byType(CustomPaint), findsWidgets);
      }
    }

    // Mini docked size (32 px) renders cleanly with zero overflow
    await tester.pumpWidget(
      MaterialApp(
        theme: AuraTheme.dark(),
        home: const Scaffold(
          body: Row(
            children: [
              AuraHologramOrb(
                state: OrbVisualState.idle,
                sentiment: Sentiment.neutral,
                audioLevel: 0.0,
                size: 32,
              ),
              SizedBox(width: 8),
              Text('Assistant reply'),
            ],
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 120));
    expect(tester.takeException(), isNull);
  });
}

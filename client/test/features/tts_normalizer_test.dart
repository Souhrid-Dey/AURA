import 'package:aura_client/features/voice/tts_normalizer.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('normalizeForTts strips markdown and expands numbers & symbols', () {
    expect(
      normalizeForTts('Check [this doc](https://example.org) with **bold** & `code`.'),
      'Check this doc with bold and code.',
    );

    expect(
      normalizeForTts('Memory is 15 out of 24 GB and 50% free.'),
      'Memory is fifteen out of twenty four GB and fifty percent free.',
    );

    expect(
      normalizeForTts('Version 3.14 costs \$42.'),
      'Version three point one four costs forty two dollars.',
    );
  });
}

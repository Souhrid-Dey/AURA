import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/features/sentiment/sentiment_classifier.dart';
import 'package:aura_client/features/sentiment/wordpiece_tokenizer.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const sampleVocab = '''
[PAD]
[UNK]
[CLS]
[SEP]
hello
world
play
##ing
!
''';

  test('WordPieceTokenizer handles empty text, emojis, subwords, and truncation', () {
    final tok = WordPieceTokenizer.loadFromVocabString(sampleVocab);

    final empty = tok.encode('', maxLen: 8);
    expect(empty.inputIds.length, 8);
    expect(empty.inputIds[0], 2); // [CLS]
    expect(empty.inputIds[1], 3); // [SEP]
    expect(empty.attentionMask.sublist(0, 4), [1, 1, 0, 0]);

    final subword = tok.encode('Playing 🔥🔥!', maxLen: 8);
    expect(subword.inputIds.sublist(0, 7), [2, 6, 7, 1, 1, 8, 3]);

    final longText = List.filled(200, 'hello').join(' ');
    final truncated = tok.encode(longText, maxLen: 128);
    expect(truncated.inputIds.length, 128);
    expect(truncated.inputIds.first, 2);
    expect(truncated.inputIds.last, 3);
  });

  test('mapGoEmotionsToSentiment collapses 28 logits to 4 AURA sentiments', () {
    List<double> oneHot(int idx) =>
        List<double>.generate(28, (i) => i == idx ? 6.0 : -4.0);

    expect(mapGoEmotionsToSentiment(oneHot(19)), Sentiment.stressed); // nervousness
    expect(mapGoEmotionsToSentiment(oneHot(14)), Sentiment.stressed); // fear
    expect(mapGoEmotionsToSentiment(oneHot(13)), Sentiment.excited); // excitement
    expect(mapGoEmotionsToSentiment(oneHot(17)), Sentiment.excited); // joy
    expect(mapGoEmotionsToSentiment(oneHot(2)), Sentiment.frustrated); // anger
    expect(mapGoEmotionsToSentiment(oneHot(3)), Sentiment.frustrated); // annoyance
    expect(mapGoEmotionsToSentiment(oneHot(27)), Sentiment.neutral); // neutral
  });

  test('SentimentClassifier safely falls back to neutral when uninitialized', () async {
    final clf = SentimentClassifier();
    expect(await clf.classify('I am stressed!'), Sentiment.neutral);
    await clf.dispose();
  });

  test('WordPieceTokenizer and SentimentClassifier encode dynamic seqLen <= 128', () {
    final tok = WordPieceTokenizer.loadFromVocabString(sampleVocab);
    final shortTok = tok.encode('hello world', maxLen: 128, padToMaxLen: false);
    expect(shortTok.inputIds.length, 4);
    expect(shortTok.attentionMask, [1, 1, 1, 1]);

    final encoded = SentimentClassifier.encodeInput(tok, 'hello world');
    expect(encoded.inputIds.length, 4);

    final longText = List.filled(200, 'hello').join(' ');
    final capped = SentimentClassifier.encodeInput(tok, longText);
    expect(capped.inputIds.length, 128);
  });

  test('WordPieceTokenizer strips Latin accents before vocab lookup', () {
    const accentedVocab = '''
[PAD]
[UNK]
[CLS]
[SEP]
cafe
naive
''';
    final tok = WordPieceTokenizer.loadFromVocabString(accentedVocab);
    final encoded = tok.encode('Café naïve', maxLen: 6, padToMaxLen: false);
    expect(encoded.inputIds, [2, 4, 5, 3]);
  });
}

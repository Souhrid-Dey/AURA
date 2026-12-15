import 'dart:io';
import 'dart:math' as math;

import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/features/sentiment/wordpiece_tokenizer.dart';
import 'package:flutter_onnxruntime/flutter_onnxruntime.dart';

// GoEmotions 28-class indices collapsed into AURA's 4 delivery buckets.
const Set<int> _stressedIndices = {6, 12, 14, 16, 19, 24, 25};
const Set<int> _excitedIndices = {0, 1, 13, 15, 17, 18, 20, 21, 26};
const Set<int> _frustratedIndices = {2, 3, 9, 10, 11};

/// Deterministically maps 28 GoEmotions logits onto AURA's 4 sentiment buckets.
Sentiment mapGoEmotionsToSentiment(List<double> logits) {
  if (logits.isEmpty) return Sentiment.neutral;

  final maxLogit = logits.reduce(math.max);
  final exps = logits.map((v) => math.exp(v - maxLogit)).toList();
  final sumExp = exps.fold<double>(0.0, (a, b) => a + b);
  if (sumExp <= 0) return Sentiment.neutral;
  final probs = exps.map((e) => e / sumExp).toList();

  var stressedScore = 0.0;
  var excitedScore = 0.0;
  var frustratedScore = 0.0;
  var neutralScore = 0.0;

  for (var i = 0; i < probs.length; i++) {
    final p = probs[i];
    if (_stressedIndices.contains(i)) {
      stressedScore += p;
    } else if (_excitedIndices.contains(i)) {
      excitedScore += p;
    } else if (_frustratedIndices.contains(i)) {
      frustratedScore += p;
    } else {
      neutralScore += p;
    }
  }

  final bestEmotion = [
    (Sentiment.stressed, stressedScore),
    (Sentiment.excited, excitedScore),
    (Sentiment.frustrated, frustratedScore),
  ].reduce((a, b) => a.$2 >= b.$2 ? a : b);

  if (bestEmotion.$2 < 0.25 || neutralScore > bestEmotion.$2) {
    return Sentiment.neutral;
  }
  return bestEmotion.$1;
}

/// On-device INT8 DistilBERT GoEmotions classifier via `flutter_onnxruntime`.
class SentimentClassifier {
  OnnxRuntime? _ort;
  OrtSession? _session;
  WordPieceTokenizer? _tokenizer;

  bool get isReady => _session != null && _tokenizer != null;

  Future<void> init(String modelPath, String vocabPath) async {
    final vocabText = await File(vocabPath).readAsString();
    _tokenizer = WordPieceTokenizer.loadFromVocabString(vocabText);
    _ort = OnnxRuntime();
    _session = await _ort!.createSession(
      modelPath,
      options: OrtSessionOptions(intraOpNumThreads: 2),
    );
  }

  static TokenizedInput encodeInput(
    WordPieceTokenizer tokenizer,
    String text, {
    int maxLen = 128,
  }) {
    return tokenizer.encode(text, maxLen: maxLen, padToMaxLen: false);
  }

  Future<Sentiment> classify(String text) async {
    final session = _session;
    final tokenizer = _tokenizer;
    if (session == null || tokenizer == null || text.trim().isEmpty) {
      return Sentiment.neutral;
    }

    final encoded = encodeInput(tokenizer, text);
    final seqLen = encoded.inputIds.length;
    final idsTensor = await OrtValue.fromList(encoded.inputIds, [1, seqLen]);
    final maskTensor = await OrtValue.fromList(encoded.attentionMask, [1, seqLen]);

    Map<String, OrtValue>? outputs;
    try {
      outputs = await session.run({
        'input_ids': idsTensor,
        'attention_mask': maskTensor,
      });
      if (outputs.isEmpty) return Sentiment.neutral;
      final raw = await outputs.values.first.asFlattenedList();
      final logits = raw.map((e) => (e as num).toDouble()).toList();
      return mapGoEmotionsToSentiment(logits);
    } finally {
      await idsTensor.dispose();
      await maskTensor.dispose();
      if (outputs != null) {
        for (final out in outputs.values) {
          await out.dispose();
        }
      }
    }
  }

  Future<void> dispose() async {
    await _session?.close();
    _session = null;
    _tokenizer = null;
  }
}

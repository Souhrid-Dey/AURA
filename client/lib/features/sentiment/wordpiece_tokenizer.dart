import 'dart:typed_data';

class TokenizedInput {
  const TokenizedInput({
    required this.inputIds,
    required this.attentionMask,
  });

  final Int64List inputIds;
  final Int64List attentionMask;
}

/// Pure-Dart WordPiece tokenizer compatible with `distilbert-base-uncased` `vocab.txt`.
class WordPieceTokenizer {
  WordPieceTokenizer._(this._vocab);

  final Map<String, int> _vocab;

  static const int _maxWordChars = 100;
  static final RegExp _basicSplitRe = RegExp(r'\s+');

  factory WordPieceTokenizer.loadFromVocabString(String vocabContent) {
    final map = <String, int>{};
    final lines = vocabContent.split(RegExp(r'\r?\n'));
    for (var i = 0; i < lines.length; i++) {
      final token = lines[i].trim();
      if (token.isNotEmpty) {
        map[token] = map.length;
      }
    }
    return WordPieceTokenizer._(map);
  }

  int get _padId => _vocab['[PAD]'] ?? 0;
  int get _unkId => _vocab['[UNK]'] ?? 100;
  int get _clsId => _vocab['[CLS]'] ?? 101;
  int get _sepId => _vocab['[SEP]'] ?? 102;

  static bool _isPunctuationOrSymbol(int rune) {
    if ((rune >= 33 && rune <= 47) ||
        (rune >= 58 && rune <= 64) ||
        (rune >= 91 && rune <= 96) ||
        (rune >= 123 && rune <= 126)) {
      return true;
    }
    // Separate non-ASCII symbols/emojis cleanly as standalone tokens
    return rune > 127;
  }

  static const Map<int, String> _latinFold = {
    0x00E0: 'a', 0x00E1: 'a', 0x00E2: 'a', 0x00E3: 'a', 0x00E4: 'a', 0x00E5: 'a',
    0x00E7: 'c',
    0x00E8: 'e', 0x00E9: 'e', 0x00EA: 'e', 0x00EB: 'e',
    0x00EC: 'i', 0x00ED: 'i', 0x00EE: 'i', 0x00EF: 'i',
    0x00F1: 'n',
    0x00F2: 'o', 0x00F3: 'o', 0x00F4: 'o', 0x00F5: 'o', 0x00F6: 'o', 0x00F8: 'o',
    0x00F9: 'u', 0x00FA: 'u', 0x00FB: 'u', 0x00FC: 'u',
    0x00FD: 'y', 0x00FF: 'y',
  };

  static String _stripAccents(String input) {
    final out = StringBuffer();
    for (final rune in input.runes) {
      if (rune >= 0x0300 && rune <= 0x036F) {
        continue;
      }
      final folded = _latinFold[rune];
      if (folded != null) {
        out.write(folded);
      } else {
        out.writeCharCode(rune);
      }
    }
    return out.toString();
  }

  List<String> _basicTokenize(String text) {
    final lower = _stripAccents(text.toLowerCase()).trim();
    if (lower.isEmpty) return const [];

    final tokens = <String>[];
    for (final rawWord in lower.split(_basicSplitRe)) {
      if (rawWord.isEmpty) continue;
      final buf = StringBuffer();
      for (final rune in rawWord.runes) {
        if (_isPunctuationOrSymbol(rune)) {
          if (buf.isNotEmpty) {
            tokens.add(buf.toString());
            buf.clear();
          }
          tokens.add(String.fromCharCode(rune));
        } else {
          buf.writeCharCode(rune);
        }
      }
      if (buf.isNotEmpty) {
        tokens.add(buf.toString());
      }
    }
    return tokens;
  }

  List<int> _wordPieceIds(String word) {
    if (word.length > _maxWordChars) return [_unkId];
    final ids = <int>[];
    var start = 0;

    while (start < word.length) {
      var end = word.length;
      int? matchedId;
      while (start < end) {
        final piece =
            start == 0 ? word.substring(start, end) : '##${word.substring(start, end)}';
        final candidate = _vocab[piece];
        if (candidate != null) {
          matchedId = candidate;
          break;
        }
        end--;
      }
      if (matchedId == null) {
        return [_unkId];
      }
      ids.add(matchedId);
      start = end;
    }
    return ids;
  }

  TokenizedInput encode(String text, {int maxLen = 128, bool padToMaxLen = true}) {
    final subwordIds = <int>[];
    final budget = maxLen - 2;
    for (final word in _basicTokenize(text)) {
      for (final id in _wordPieceIds(word)) {
        if (subwordIds.length >= budget) break;
        subwordIds.add(id);
      }
      if (subwordIds.length >= budget) break;
    }

    final targetLen = padToMaxLen ? maxLen : subwordIds.length + 2;
    final ids = Int64List(targetLen)..fillRange(0, targetLen, _padId);
    final mask = Int64List(targetLen);

    ids[0] = _clsId;
    mask[0] = 1;
    for (var i = 0; i < subwordIds.length; i++) {
      ids[i + 1] = subwordIds[i];
      mask[i + 1] = 1;
    }
    final sepIndex = subwordIds.length + 1;
    ids[sepIndex] = _sepId;
    mask[sepIndex] = 1;

    return TokenizedInput(inputIds: ids, attentionMask: mask);
  }
}

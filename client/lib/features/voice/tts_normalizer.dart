/// Lightweight English text normalizer so lexicon-based VITS models
/// (which lack eSpeak-NG) pronounce Markdown, currency, percents, and numbers.
String normalizeForTts(String raw) {
  var text = raw.trim();
  if (text.isEmpty) return '';

  // Strip Markdown links [label](url) -> label
  text = text.replaceAllMapped(
    RegExp(r'\[([^\]]+)\]\([^)]+\)'),
    (m) => m.group(1) ?? '',
  );
  // Strip inline code/bold/italic markers and headings
  text = text.replaceAll(RegExp(r'```[\s\S]*?```'), ' ');
  text = text.replaceAll(RegExp(r'[`*_~#>]+'), '');

  // Common symbols & abbreviations
  text = text.replaceAll('&', ' and ');
  text = text.replaceAll(RegExp(r'\be\.g\.', caseSensitive: false), 'for example');
  text = text.replaceAll(RegExp(r'\bi\.e\.', caseSensitive: false), 'that is');
  text = text.replaceAll(RegExp(r'\bvs\.', caseSensitive: false), 'versus');
  text = text.replaceAll(RegExp(r'\betc\.', caseSensitive: false), 'et cetera');

  // Currency: $42 or $3.14
  text = text.replaceAllMapped(
    RegExp(r'\$(\d+(?:\.\d+)?)'),
    (m) => '${_numberPhrase(m.group(1)!)} dollars',
  );

  // Percentage: 50%
  text = text.replaceAllMapped(
    RegExp(r'(\d+(?:\.\d+)?)%'),
    (m) => '${_numberPhrase(m.group(1)!)} percent',
  );

  // Remaining standalone numbers / decimals
  text = text.replaceAllMapped(
    RegExp(r'\b\d+(?:\.\d+)?\b'),
    (m) => _numberPhrase(m.group(0)!),
  );

  return text.replaceAll(RegExp(r'\s+'), ' ').trim();
}

String _numberPhrase(String numStr) {
  final parts = numStr.split('.');
  final whole = int.tryParse(parts[0]);
  if (whole == null) return numStr;

  final wholeWords = _intToWords(whole);
  if (parts.length == 1) return wholeWords;

  final fracDigits = parts[1]
      .split('')
      .map((d) => _ones[int.tryParse(d) ?? 0])
      .join(' ');
  return '$wholeWords point $fracDigits';
}

const _ones = [
  'zero',
  'one',
  'two',
  'three',
  'four',
  'five',
  'six',
  'seven',
  'eight',
  'nine',
];

const _teens = [
  'ten',
  'eleven',
  'twelve',
  'thirteen',
  'fourteen',
  'fifteen',
  'sixteen',
  'seventeen',
  'eighteen',
  'nineteen',
];

const _tens = [
  '',
  '',
  'twenty',
  'thirty',
  'forty',
  'fifty',
  'sixty',
  'seventy',
  'eighty',
  'ninety',
];

String _intToWords(int n) {
  if (n < 10) return _ones[n];
  if (n < 20) return _teens[n - 10];
  if (n < 100) {
    final rem = n % 10;
    return rem == 0 ? _tens[n ~/ 10] : '${_tens[n ~/ 10]} ${_ones[rem]}';
  }
  if (n < 1000) {
    final rem = n % 100;
    final head = '${_ones[n ~/ 100]} hundred';
    return rem == 0 ? head : '$head ${_intToWords(rem)}';
  }
  if (n < 1000000) {
    final rem = n % 1000;
    final head = '${_intToWords(n ~/ 1000)} thousand';
    return rem == 0 ? head : '$head ${_intToWords(rem)}';
  }
  return n.toString().split('').map((d) => _ones[int.tryParse(d) ?? 0]).join(' ');
}

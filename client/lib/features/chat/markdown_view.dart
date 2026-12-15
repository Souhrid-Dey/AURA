import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// Pure-Dart FOSS Markdown renderer supporting headings, bold/italic/inline-code,
/// bullet lists, and fenced code blocks with one-tap clipboard copy.
class MarkdownMessageView extends StatelessWidget {
  const MarkdownMessageView({super.key, required this.text});

  final String text;

  static final RegExp _fenceRe = RegExp(
    r'```([a-zA-Z0-9_+-]*)\r?\n([\s\S]*?)```',
    multiLine: true,
  );
  static final RegExp _inlineRe = RegExp(
    r'(`[^`\n]+`|\*\*[^*\n]+\*\*|\*[^*\n]+\*)',
  );

  @override
  Widget build(BuildContext context) {
    final segments = _splitSegments(text);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final seg in segments)
          if (seg.isCode)
            _CodeBlockCard(
              key: Key('code_block_${seg.codeIndex}'),
              codeIndex: seg.codeIndex,
              language: seg.language,
              code: seg.content,
            )
          else if (seg.content.trim().isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: _buildProseBlock(context, seg.content),
            ),
      ],
    );
  }

  List<_MarkdownSegment> _splitSegments(String raw) {
    final out = <_MarkdownSegment>[];
    var cursor = 0;
    var codeIdx = 0;
    for (final match in _fenceRe.allMatches(raw)) {
      if (match.start > cursor) {
        out.add(_MarkdownSegment.prose(raw.substring(cursor, match.start)));
      }
      final lang = (match.group(1) ?? '').trim();
      final body = (match.group(2) ?? '').replaceFirst(RegExp(r'\r?\n$'), '');
      out.add(_MarkdownSegment.code(codeIdx++, lang, body));
      cursor = match.end;
    }
    if (cursor < raw.length) {
      out.add(_MarkdownSegment.prose(raw.substring(cursor)));
    }
    return out;
  }

  Widget _buildProseBlock(BuildContext context, String block) {
    final baseStyle = Theme.of(context).textTheme.bodyMedium ?? const TextStyle();
    final spans = <InlineSpan>[];
    final lines = block.split(RegExp(r'\r?\n'));
    for (var i = 0; i < lines.length; i++) {
      if (i > 0) spans.add(const TextSpan(text: '\n'));
      final line = lines[i];
      if (line.startsWith('### ')) {
        spans.addAll(
          _parseInline(
            line.substring(4),
            baseStyle.copyWith(fontWeight: FontWeight.w600, fontSize: (baseStyle.fontSize ?? 14) + 1),
            context,
          ),
        );
      } else if (line.startsWith('## ')) {
        spans.addAll(
          _parseInline(
            line.substring(3),
            baseStyle.copyWith(fontWeight: FontWeight.bold, fontSize: (baseStyle.fontSize ?? 14) + 2),
            context,
          ),
        );
      } else if (line.startsWith('# ')) {
        spans.addAll(
          _parseInline(
            line.substring(2),
            baseStyle.copyWith(fontWeight: FontWeight.bold, fontSize: (baseStyle.fontSize ?? 14) + 4),
            context,
          ),
        );
      } else if (line.startsWith('- ') || line.startsWith('* ')) {
        spans.add(TextSpan(text: '• ', style: baseStyle));
        spans.addAll(_parseInline(line.substring(2), baseStyle, context));
      } else {
        spans.addAll(_parseInline(line, baseStyle, context));
      }
    }
    return SelectableText.rich(TextSpan(children: spans));
  }

  List<InlineSpan> _parseInline(
    String line,
    TextStyle baseStyle,
    BuildContext context,
  ) {
    final spans = <InlineSpan>[];
    var cursor = 0;
    final codeBg = Theme.of(context).colorScheme.surfaceContainerHighest;
    for (final m in _inlineRe.allMatches(line)) {
      if (m.start > cursor) {
        spans.add(TextSpan(text: line.substring(cursor, m.start), style: baseStyle));
      }
      final token = m.group(0)!;
      if (token.startsWith('`') && token.endsWith('`') && token.length >= 2) {
        spans.add(
          TextSpan(
            text: token.substring(1, token.length - 1),
            style: baseStyle.copyWith(
              fontFamily: 'monospace',
              backgroundColor: codeBg,
            ),
          ),
        );
      } else if (token.startsWith('**') && token.endsWith('**') && token.length >= 4) {
        spans.add(
          TextSpan(
            text: token.substring(2, token.length - 2),
            style: baseStyle.copyWith(fontWeight: FontWeight.bold),
          ),
        );
      } else if (token.startsWith('*') && token.endsWith('*') && token.length >= 2) {
        spans.add(
          TextSpan(
            text: token.substring(1, token.length - 1),
            style: baseStyle.copyWith(fontStyle: FontStyle.italic),
          ),
        );
      }
      cursor = m.end;
    }
    if (cursor < line.length) {
      spans.add(TextSpan(text: line.substring(cursor), style: baseStyle));
    }
    return spans;
  }
}

class _MarkdownSegment {
  const _MarkdownSegment._({
    required this.isCode,
    required this.codeIndex,
    required this.language,
    required this.content,
  });

  factory _MarkdownSegment.prose(String content) => _MarkdownSegment._(
        isCode: false,
        codeIndex: -1,
        language: '',
        content: content,
      );

  factory _MarkdownSegment.code(int index, String language, String content) =>
      _MarkdownSegment._(
        isCode: true,
        codeIndex: index,
        language: language,
        content: content,
      );

  final bool isCode;
  final int codeIndex;
  final String language;
  final String content;
}

class _CodeBlockCard extends StatefulWidget {
  const _CodeBlockCard({
    super.key,
    required this.codeIndex,
    required this.language,
    required this.code,
  });

  final int codeIndex;
  final String language;
  final String code;

  @override
  State<_CodeBlockCard> createState() => _CodeBlockCardState();
}

class _CodeBlockCardState extends State<_CodeBlockCard> {
  bool _copied = false;
  Timer? _resetTimer;

  Future<void> _copy() async {
    await Clipboard.setData(ClipboardData(text: widget.code));
    if (!mounted) return;
    setState(() => _copied = true);
    _resetTimer?.cancel();
    _resetTimer = Timer(const Duration(seconds: 1), () {
      if (mounted) setState(() => _copied = false);
    });
  }

  @override
  void dispose() {
    _resetTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      margin: const EdgeInsets.symmetric(vertical: 6),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: scheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  widget.language.isEmpty ? 'code' : widget.language,
                  style: Theme.of(context).textTheme.labelSmall,
                ),
                IconButton(
                  key: Key('copy_code_${widget.codeIndex}'),
                  icon: Icon(
                    _copied ? Icons.check : Icons.copy_all_outlined,
                    size: 16,
                  ),
                  tooltip: _copied ? 'Copied' : 'Copy code',
                  visualDensity: VisualDensity.compact,
                  onPressed: _copy,
                ),
              ],
            ),
          ),
          const Divider(height: 1),
          Padding(
            padding: const EdgeInsets.all(10),
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: SelectableText(
                widget.code,
                style: const TextStyle(fontFamily: 'monospace', fontSize: 13),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

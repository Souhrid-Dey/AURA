import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:material_ui/material_ui.dart';

/// 2nd-Brain encrypted memory manager sheet: list, filter, pin (/remember parity), and forget.
class MemoriesSheet extends StatefulWidget {
  const MemoriesSheet({super.key, required this.controller});

  final ChatController controller;

  @override
  State<MemoriesSheet> createState() => _MemoriesSheetState();
}

class _MemoriesSheetState extends State<MemoriesSheet> {
  final _newMemoryCtrl = TextEditingController();
  String? _selectedKind;
  bool _submitting = false;

  @override
  void initState() {
    super.initState();
    widget.controller.loadMemories();
  }

  @override
  void dispose() {
    _newMemoryCtrl.dispose();
    super.dispose();
  }

  Future<void> _pinMemory() async {
    final text = _newMemoryCtrl.text.trim();
    if (text.isEmpty || _submitting) return;
    setState(() => _submitting = true);
    try {
      await widget.controller.addMemory(text);
      _newMemoryCtrl.clear();
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return SafeArea(
      child: Padding(
        padding: EdgeInsets.only(
          left: 16,
          right: 16,
          top: 16,
          bottom: MediaQuery.of(context).viewInsets.bottom + 16,
        ),
        child: ListenableBuilder(
          listenable: widget.controller,
          builder: (context, _) {
            final items = _selectedKind == null
                ? widget.controller.memories
                : widget.controller.memories
                    .where((m) => m.kind == _selectedKind)
                    .toList();

            return Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  children: [
                    Icon(
                      Icons.psychology_alt_outlined,
                      color: theme.colorScheme.primary,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        '2nd Brain Memories',
                        style: theme.textTheme.titleMedium,
                      ),
                    ),
                    IconButton(
                      tooltip: 'Refresh Memories',
                      icon: const Icon(Icons.refresh),
                      onPressed: () =>
                          widget.controller.loadMemories(kind: _selectedKind),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 6,
                  children: [
                    for (final entry in <(String?, String)>[
                      (null, 'All'),
                      ('fact', 'Facts'),
                      ('episodic', 'Episodic'),
                      ('preference', 'Preferences'),
                    ])
                      ChoiceChip(
                        label: Text(entry.$2),
                        selected: _selectedKind == entry.$1,
                        onSelected: (_) {
                          setState(() => _selectedKind = entry.$1);
                          widget.controller.loadMemories(kind: entry.$1);
                        },
                      ),
                  ],
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        key: const Key('new_memory_input'),
                        controller: _newMemoryCtrl,
                        onSubmitted: (_) => _pinMemory(),
                        decoration: const InputDecoration(
                          hintText: 'Pin a fact or decision to remember...',
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    FilledButton(
                      key: const Key('add_memory_button'),
                      onPressed: _submitting ? null : _pinMemory,
                      child: const Text('Pin'),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Flexible(
                  child: items.isEmpty
                      ? Padding(
                          padding: const EdgeInsets.symmetric(vertical: 24),
                          child: Text(
                            'No 2nd-brain memories stored yet. Use /remember or pin one above.',
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: theme.colorScheme.onSurfaceVariant,
                            ),
                            textAlign: TextAlign.center,
                          ),
                        )
                      : ListView.separated(
                          shrinkWrap: true,
                          itemCount: items.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 8),
                          itemBuilder: (ctx, idx) {
                            final mem = items[idx];
                            return Card(
                              child: Padding(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 12,
                                  vertical: 10,
                                ),
                                child: Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          Row(
                                            children: [
                                              Container(
                                                padding:
                                                    const EdgeInsets.symmetric(
                                                  horizontal: 6,
                                                  vertical: 2,
                                                ),
                                                decoration: BoxDecoration(
                                                  color: theme
                                                      .colorScheme.primary
                                                      .withValues(alpha: 0.18),
                                                  borderRadius:
                                                      BorderRadius.circular(6),
                                                ),
                                                child: Text(
                                                  mem.kind.toUpperCase(),
                                                  style: theme
                                                      .textTheme.labelSmall
                                                      ?.copyWith(
                                                    color: theme
                                                        .colorScheme.secondary,
                                                  ),
                                                ),
                                              ),
                                              if (mem.topicKey.isNotEmpty) ...[
                                                const SizedBox(width: 6),
                                                Flexible(
                                                  child: Text(
                                                    mem.topicKey,
                                                    maxLines: 1,
                                                    overflow:
                                                        TextOverflow.ellipsis,
                                                    style: theme
                                                        .textTheme.labelSmall
                                                        ?.copyWith(
                                                      color: theme.colorScheme
                                                          .onSurfaceVariant,
                                                    ),
                                                  ),
                                                ),
                                              ],
                                            ],
                                          ),
                                          const SizedBox(height: 6),
                                          Text(
                                            mem.content,
                                            style: theme.textTheme.bodyMedium,
                                          ),
                                        ],
                                      ),
                                    ),
                                    IconButton(
                                      key: Key('delete_memory_${mem.id}'),
                                      tooltip: 'Forget Memory',
                                      icon: const Icon(
                                        Icons.delete_outline,
                                        size: 18,
                                      ),
                                      onPressed: () =>
                                          widget.controller.deleteMemory(mem.id),
                                    ),
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

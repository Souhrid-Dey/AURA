import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/auth/user_preferences.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/chat/markdown_view.dart';
import 'package:aura_client/features/chat/settings_sheet.dart';
import 'package:material_ui/material_ui.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({
    super.key,
    required this.controller,
    this.tokenStore,
    this.preferencesStore,
  });

  final ChatController controller;
  final SecureTokenStore? tokenStore;
  final UserPreferencesStore? preferencesStore;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _inputController = TextEditingController();

  @override
  void dispose() {
    _inputController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final text = _inputController.text.trim();
    if (text.isEmpty) return;
    _inputController.clear();
    await widget.controller.sendMessage(text);
  }

  Future<void> _openSaveNoteDialog(ChatMessageItem msg) async {
    final titleCtrl = TextEditingController(text: 'AURA Note');
    final savedPath = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Save to Vault Inbox'),
        content: TextField(
          controller: titleCtrl,
          decoration: const InputDecoration(labelText: 'Note Title'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () async {
              final res = await widget.controller.saveNoteToInbox(
                titleCtrl.text.trim(),
                msg.content,
              );
              if (ctx.mounted) Navigator.of(ctx).pop(res);
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
    titleCtrl.dispose();
    if (savedPath != null && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Saved to $savedPath')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final ctrl = widget.controller;
        return Scaffold(
          appBar: AppBar(
            title: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text('AURA'),
                const SizedBox(width: 10),
                _ConnectionStatusPill(state: ctrl.connectionState),
              ],
            ),
            actions: [
              IconButton(
                key: const Key('theme_toggle_button'),
                icon: Icon(ctrl.isDarkTheme ? Icons.light_mode : Icons.dark_mode),
                tooltip: 'Toggle Theme',
                onPressed: ctrl.toggleThemeMode,
              ),
              if (widget.tokenStore != null)
                IconButton(
                  icon: const Icon(Icons.security),
                  tooltip: 'Connection & Keys',
                  onPressed: () async {
                    final saved = await showModalBottomSheet<bool>(
                      context: context,
                      isScrollControlled: true,
                      builder: (_) => SettingsSheet(
                        tokenStore: widget.tokenStore!,
                        preferencesStore: widget.preferencesStore,
                      ),
                    );
                    if (saved == true && mounted) {
                      try {
                        await ctrl.reloadConnection();
                      } catch (err) {
                        if (mounted) {
                          ScaffoldMessenger.of(this.context).showSnackBar(
                            SnackBar(content: Text('Reconnect failed: $err')),
                          );
                        }
                      }
                    }
                  },
                ),
            ],
          ),
          drawer: Drawer(
            child: SafeArea(
              child: Column(
                children: [
                  ListTile(
                    leading: const Icon(Icons.add_comment_outlined),
                    title: const Text('New Chat'),
                    trailing: IconButton(
                      icon: const Icon(Icons.refresh),
                      tooltip: 'Refresh Sessions',
                      onPressed: ctrl.refreshSessions,
                    ),
                    onTap: () async {
                      Navigator.of(context).pop();
                      await ctrl.startNewSession();
                    },
                  ),
                  const Divider(height: 1),
                  Expanded(
                    child: ListView.builder(
                      itemCount: ctrl.sessions.length,
                      itemBuilder: (ctx, index) {
                        final item = ctrl.sessions[index];
                        final active = item.id == ctrl.sessionId;
                        return ListTile(
                          selected: active,
                          leading: const Icon(Icons.chat_bubble_outline),
                          title: Text(
                            item.title?.isNotEmpty == true
                                ? item.title!
                                : item.id,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          trailing: IconButton(
                            icon: const Icon(Icons.delete_outline, size: 18),
                            onPressed: () => ctrl.deleteSession(item.id),
                          ),
                          onTap: () async {
                            Navigator.of(ctx).pop();
                            await ctrl.selectSession(item.id);
                          },
                        );
                      },
                    ),
                  ),
                ],
              ),
            ),
          ),
          body: Column(
            children: [
              if (ctrl.assetBannerMessage != null)
                MaterialBanner(
                  content: Column(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(ctrl.assetBannerMessage!),
                      if (ctrl.isDownloadingModels) ...[
                        const SizedBox(height: 6),
                        LinearProgressIndicator(
                          value: ctrl.modelDownloadProgress > 0
                              ? ctrl.modelDownloadProgress
                              : null,
                        ),
                      ],
                    ],
                  ),
                  actions: [
                    if (ctrl.hasMissingModels && !ctrl.isDownloadingModels)
                      TextButton(
                        key: const Key('download_models_button'),
                        onPressed: ctrl.downloadAndInitializeModels,
                        child: const Text('Download Models'),
                      ),
                    TextButton(
                      onPressed: () => ctrl.setAssetBanner(null),
                      child: const Text('Dismiss'),
                    ),
                  ],
                ),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 6,
                      runSpacing: 4,
                      children: IoMode.values
                          .map(
                            (mode) => ChoiceChip(
                              label: Text(mode.label),
                              selected: ctrl.ioMode == mode,
                              onSelected: (_) => ctrl.setIoMode(mode),
                            ),
                          )
                          .toList(),
                    ),
                    const SizedBox(height: 6),
                    Wrap(
                      spacing: 6,
                      runSpacing: 4,
                      children: [
                        for (final rm in ReasoningMode.values)
                          ChoiceChip(
                            label: Text(
                              rm.name[0].toUpperCase() + rm.name.substring(1),
                            ),
                            selected: ctrl.reasoningMode == rm,
                            onSelected: (_) => ctrl.setReasoningMode(rm),
                          ),
                        FilterChip(
                          label: const Text('Vault RAG'),
                          selected: ctrl.useRag,
                          onSelected: ctrl.toggleRag,
                        ),
                        FilterChip(
                          label: const Text('Web Search'),
                          selected: ctrl.useWeb,
                          onSelected: ctrl.toggleWeb,
                        ),
                        FilterChip(
                          label: const Text('Raw Tone'),
                          selected: !ctrl.toneEnabled,
                          onSelected: (raw) => ctrl.toggleToneEnabled(!raw),
                        ),
                        FilterChip(
                          label: const Text('Headphones'),
                          selected: ctrl.headphonesFullDuplex,
                          onSelected: ctrl.toggleHeadphonesFullDuplex,
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const Divider(height: 1),
              Expanded(
                child: ListView.builder(
                  padding: const EdgeInsets.all(12),
                  itemCount: ctrl.messages.length,
                  itemBuilder: (context, index) {
                    final msg = ctrl.messages[index];
                    return Align(
                      alignment: msg.isUser
                          ? Alignment.centerRight
                          : Alignment.centerLeft,
                      child: Card(
                        margin: const EdgeInsets.symmetric(vertical: 6),
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              if (!msg.isUser && msg.thinking.isNotEmpty)
                                ExpansionTile(
                                  tilePadding: EdgeInsets.zero,
                                  title: Text(
                                    'Thinking (${msg.model.isEmpty ? 'deep' : msg.model})',
                                    style:
                                        Theme.of(context).textTheme.bodySmall,
                                  ),
                                  children: [
                                    SelectableText(msg.thinking),
                                  ],
                                ),
                              if (!msg.isUser && msg.content.isNotEmpty)
                                MarkdownMessageView(text: msg.content)
                              else
                                SelectableText(
                                  msg.content.isEmpty && !msg.isUser
                                      ? '...'
                                      : msg.content,
                                ),
                              if (!msg.isUser &&
                                  (msg.ragSources.isNotEmpty ||
                                      msg.webSources.isNotEmpty))
                                Padding(
                                  padding: const EdgeInsets.only(top: 8),
                                  child: Wrap(
                                    spacing: 6,
                                    children: [
                                      for (final src in msg.ragSources)
                                        Chip(label: Text('Vault: $src')),
                                      for (final url in msg.webSources)
                                        Chip(label: Text('Web: $url')),
                                    ],
                                  ),
                                ),
                              if (!msg.isUser && msg.content.isNotEmpty)
                                Align(
                                  alignment: Alignment.centerRight,
                                  child: TextButton.icon(
                                    icon: const Icon(Icons.bookmark_add_outlined,
                                        size: 16),
                                    label: const Text('Save to Vault'),
                                    onPressed: () => _openSaveNoteDialog(msg),
                                  ),
                                ),
                            ],
                          ),
                        ),
                      ),
                    );
                  },
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(8),
                child: Row(
                  children: [
                    if (ctrl.ioMode.usesMicInput)
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          GestureDetector(
                            key: const Key('mic_button'),
                            behavior: HitTestBehavior.opaque,
                            onTap: ctrl.toggleMicListening,
                            onLongPressStart: (_) => ctrl.startPushToTalk(),
                            onLongPressEnd: (_) => ctrl.stopPushToTalk(),
                            onLongPressCancel: () => ctrl.stopPushToTalk(),
                            child: Semantics(
                              button: true,
                              label: 'Tap to toggle mic, hold for Push-to-Talk',
                              child: Padding(
                                padding: const EdgeInsets.all(8),
                                child: Icon(
                                  ctrl.isListening ? Icons.mic : Icons.mic_none,
                                  color: ctrl.isListening
                                      ? Theme.of(context).colorScheme.error
                                      : null,
                                ),
                              ),
                            ),
                          ),
                          if (ctrl.isListening)
                            SizedBox(
                              key: const Key('mic_vu_meter'),
                              width: 28,
                              child: LinearProgressIndicator(
                                value: ctrl.currentMicLevel,
                                minHeight: 6,
                              ),
                            ),
                        ],
                      ),
                    Expanded(
                      child: TextField(
                        key: const Key('prompt_input'),
                        controller: _inputController,
                        onSubmitted: (_) => _submit(),
                        decoration: const InputDecoration(
                          hintText: 'Ask AURA...',
                          border: OutlineInputBorder(),
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    if (ctrl.isStreaming)
                      FilledButton.tonalIcon(
                        key: const Key('stop_button'),
                        icon: const Icon(Icons.stop),
                        label: const Text('Stop'),
                        onPressed: ctrl.stopCurrentRequest,
                      )
                    else
                      IconButton.filled(
                        key: const Key('send_button'),
                        icon: const Icon(Icons.send),
                        onPressed: _submit,
                      ),
                  ],
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}

class _ConnectionStatusPill extends StatelessWidget {
  const _ConnectionStatusPill({required this.state});

  final WsConnectionState state;

  @override
  Widget build(BuildContext context) {
    final (label, color) = switch (state) {
      WsConnectionState.connected => ('Connected', Colors.green),
      WsConnectionState.connecting => ('Connecting', Colors.amber),
      WsConnectionState.reconnecting => ('Reconnecting', Colors.orange),
      WsConnectionState.error => ('Error', Colors.red),
      WsConnectionState.disconnected => ('Offline', Colors.grey),
    };
    return Container(
      key: const Key('connection_status_badge'),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.5)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 7,
            height: 7,
            decoration: BoxDecoration(color: color, shape: BoxShape.circle),
          ),
          const SizedBox(width: 5),
          Text(
            label,
            style: Theme.of(context).textTheme.labelSmall,
          ),
        ],
      ),
    );
  }
}

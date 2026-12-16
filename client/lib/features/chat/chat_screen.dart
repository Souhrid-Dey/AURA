import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/auth/user_preferences.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/chat/hologram_orb.dart';
import 'package:aura_client/features/chat/markdown_view.dart';
import 'package:aura_client/features/chat/memories_sheet.dart';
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
  static const _modeTransition = Duration(milliseconds: 400);

  final _inputController = TextEditingController();
  final _inputFocusNode = FocusNode();

  @override
  void dispose() {
    _inputController.dispose();
    _inputFocusNode.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final text = _inputController.text.trim();
    if (text.isEmpty) return;
    _inputController.clear();
    await widget.controller.sendMessage(text);
  }

  void _selectIoMode(IoMode mode) {
    widget.controller.setIoMode(mode);
    if (mode == IoMode.speechSpeech) {
      _inputFocusNode.unfocus();
    } else if (mode == IoMode.textSpeech) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && widget.controller.ioMode == IoMode.textSpeech) {
          _inputFocusNode.requestFocus();
        }
      });
    }
  }

  Future<void> _openMemoriesSheet() async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => MemoriesSheet(controller: widget.controller),
    );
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
        final isFullVoice = ctrl.ioMode == IoMode.speechSpeech;
        final isTextToSpeech = ctrl.ioMode == IoMode.textSpeech;
        final showStageOrb = isFullVoice || isTextToSpeech;
        final activeAudioLevel = ctrl.isTtsPlaying
            ? ctrl.currentTtsLevel
            : (ctrl.isListening ? ctrl.currentMicLevel : 0.0);
        final lastAssistantIdx =
            ctrl.messages.lastIndexWhere((m) => !m.isUser);

        return Scaffold(
          appBar: AppBar(
            title: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                AuraHologramOrb(
                  key: const Key('app_brand_orb'),
                  state: ctrl.orbVisualState,
                  sentiment: ctrl.lastDetectedSentiment,
                  audioLevel: activeAudioLevel,
                  size: 26,
                  transitionDuration: _modeTransition,
                ),
                const SizedBox(width: 8),
                const Text('AURA'),
                const SizedBox(width: 10),
                _ConnectionStatusPill(state: ctrl.connectionState),
              ],
            ),
            actions: [
              IconButton(
                key: const Key('memories_button'),
                icon: const Icon(Icons.psychology_alt_outlined),
                tooltip: '2nd Brain Memories',
                onPressed: _openMemoriesSheet,
              ),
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
          drawer: _buildSessionDrawer(context, ctrl),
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
              _buildModeHeader(ctrl),
              const Divider(height: 1),
              Expanded(
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    // 1. Background / Full-Screen Animated Stage Hologram
                    Positioned.fill(
                      child: IgnorePointer(
                        ignoring: !isFullVoice,
                        child: AnimatedOpacity(
                          duration: const Duration(milliseconds: 280),
                          opacity: showStageOrb ? 1.0 : 0.0,
                          child: AnimatedSlide(
                            duration: _modeTransition,
                            curve: Curves.easeOutCubic,
                            offset: showStageOrb
                                ? Offset.zero
                                : const Offset(0, 0.45),
                            child: AnimatedAlign(
                              duration: _modeTransition,
                              curve: Curves.easeOutCubic,
                              alignment: isFullVoice
                                  ? const Alignment(0, -0.22)
                                  : const Alignment(0, -0.88),
                              child: showStageOrb
                                  ? GestureDetector(
                                      onTap: isFullVoice
                                          ? ctrl.toggleMicListening
                                          : null,
                                      child: AuraHologramOrb(
                                        key: const Key('hologram_stage_orb'),
                                        state: ctrl.orbVisualState,
                                        sentiment: ctrl.lastDetectedSentiment,
                                        audioLevel: activeAudioLevel,
                                        size: isFullVoice ? 196.0 : 140.0,
                                        transitionDuration: _modeTransition,
                                      ),
                                    )
                                  : const SizedBox.shrink(),
                            ),
                          ),
                        ),
                      ),
                    ),
                    // 2. Chat Stream OR Full-Voice Caption Overlay
                    if (isFullVoice)
                      _buildFullVoiceCaption(context, ctrl, lastAssistantIdx)
                    else
                      _buildChatList(
                        context,
                        ctrl,
                        lastAssistantIdx: lastAssistantIdx,
                        isTextToSpeech: isTextToSpeech,
                        activeAudioLevel: activeAudioLevel,
                      ),
                    // 3. Lower Floating Composer OR Speech-to-Speech Voice Deck
                    Align(
                      alignment: Alignment.bottomCenter,
                      child: AnimatedSwitcher(
                        duration: _modeTransition,
                        switchInCurve: Curves.easeOutCubic,
                        switchOutCurve: Curves.easeOutCubic,
                        transitionBuilder: (child, anim) => SlideTransition(
                          position: Tween<Offset>(
                            begin: const Offset(0, 0.35),
                            end: Offset.zero,
                          ).animate(anim),
                          child: FadeTransition(opacity: anim, child: child),
                        ),
                        child: isFullVoice
                            ? _buildVoiceDeck(context, ctrl)
                            : _buildFloatingComposer(context, ctrl),
                      ),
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

  Widget _buildSessionDrawer(BuildContext context, ChatController ctrl) {
    return Drawer(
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
                      item.title?.isNotEmpty == true ? item.title! : item.id,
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
    );
  }

  Widget _buildModeHeader(ChatController ctrl) {
    return Padding(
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
                    onSelected: (_) => _selectIoMode(mode),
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
    );
  }

  Widget _buildFullVoiceCaption(
    BuildContext context,
    ChatController ctrl,
    int lastAssistantIdx,
  ) {
    final theme = Theme.of(context);
    final latestReply =
        lastAssistantIdx != -1 ? ctrl.messages[lastAssistantIdx].content : '';
    final statusLabel = switch (ctrl.orbVisualState) {
      OrbVisualState.listening => 'Listening...',
      OrbVisualState.thinking => 'Thinking...',
      OrbVisualState.speaking =>
        latestReply.isNotEmpty ? latestReply : 'Speaking...',
      OrbVisualState.idle =>
        latestReply.isNotEmpty ? latestReply : 'Tap orb or hold Mic to talk',
    };

    return Align(
      alignment: const Alignment(0, 0.56),
      child: Container(
        key: const Key('voice_caption_card'),
        margin: const EdgeInsets.symmetric(horizontal: 24),
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
        constraints: const BoxConstraints(maxWidth: 520),
        decoration: BoxDecoration(
          color: theme.colorScheme.surface.withValues(alpha: 0.86),
          borderRadius: BorderRadius.circular(18),
          border: Border.all(
            color: theme.colorScheme.outline.withValues(alpha: 0.7),
          ),
        ),
        child: Text(
          statusLabel,
          maxLines: 4,
          overflow: TextOverflow.ellipsis,
          textAlign: TextAlign.center,
          style: theme.textTheme.bodyMedium,
        ),
      ),
    );
  }

  Widget _buildChatList(
    BuildContext context,
    ChatController ctrl, {
    required int lastAssistantIdx,
    required bool isTextToSpeech,
    required double activeAudioLevel,
  }) {
    if (ctrl.messages.isEmpty && !isTextToSpeech) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.only(bottom: 72),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              AuraHologramOrb(
                key: const Key('hologram_empty_orb'),
                state: ctrl.orbVisualState,
                sentiment: ctrl.lastDetectedSentiment,
                audioLevel: activeAudioLevel,
                size: 64,
                transitionDuration: _modeTransition,
              ),
              const SizedBox(height: 10),
              Text(
                'Ask AURA from your vault, memories, or the web',
                style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
              ),
            ],
          ),
        ),
      );
    }

    return ListView.builder(
      padding: EdgeInsets.fromLTRB(12, isTextToSpeech ? 156 : 12, 12, 86),
      itemCount: ctrl.messages.length,
      itemBuilder: (context, index) {
        final msg = ctrl.messages[index];
        final dockMiniOrb = !isTextToSpeech && !msg.isUser && index == lastAssistantIdx;

        final card = Card(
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
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    children: [
                      SelectableText(msg.thinking),
                    ],
                  ),
                if (!msg.isUser && msg.content.isNotEmpty)
                  MarkdownMessageView(text: msg.content)
                else
                  SelectableText(
                    msg.content.isEmpty && !msg.isUser ? '...' : msg.content,
                  ),
                if (!msg.isUser &&
                    (msg.ragSources.isNotEmpty ||
                        msg.webSources.isNotEmpty ||
                        msg.memorySources.isNotEmpty))
                  Padding(
                    padding: const EdgeInsets.only(top: 8),
                    child: Wrap(
                      spacing: 6,
                      runSpacing: 4,
                      children: [
                        for (final mem in msg.memorySources)
                          Chip(label: Text('Memory: $mem')),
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
                      icon: const Icon(Icons.bookmark_add_outlined, size: 16),
                      label: const Text('Save to Vault'),
                      onPressed: () => _openSaveNoteDialog(msg),
                    ),
                  ),
              ],
            ),
          ),
        );

        if (dockMiniOrb) {
          return Align(
            alignment: Alignment.centerLeft,
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              mainAxisSize: MainAxisSize.min,
              children: [
                Padding(
                  padding: const EdgeInsets.only(bottom: 10, right: 6),
                  child: AuraHologramOrb(
                    key: const Key('hologram_mini_orb'),
                    state: ctrl.orbVisualState,
                    sentiment: msg.sentiment ?? ctrl.lastDetectedSentiment,
                    audioLevel: activeAudioLevel,
                    size: 32,
                    transitionDuration: _modeTransition,
                  ),
                ),
                Flexible(child: card),
              ],
            ),
          );
        }

        return Align(
          alignment:
              msg.isUser ? Alignment.centerRight : Alignment.centerLeft,
          child: card,
        );
      },
    );
  }

  Widget _buildFloatingComposer(BuildContext context, ChatController ctrl) {
    final theme = Theme.of(context);
    return Container(
      key: const Key('floating_composer'),
      margin: const EdgeInsets.fromLTRB(12, 0, 12, 10),
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: theme.colorScheme.surface.withValues(alpha: 0.94),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: theme.colorScheme.primary.withValues(alpha: 0.45),
        ),
        boxShadow: [
          BoxShadow(
            color: theme.colorScheme.primary.withValues(alpha: 0.16),
            blurRadius: 14,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Row(
        children: [
          if (ctrl.ioMode.usesMicInput) _buildMicControls(context, ctrl),
          Expanded(
            child: TextField(
              key: const Key('prompt_input'),
              controller: _inputController,
              focusNode: _inputFocusNode,
              onSubmitted: (_) => _submit(),
              decoration: const InputDecoration(
                hintText: 'Ask AURA...',
                isDense: true,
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
    );
  }

  Widget _buildVoiceDeck(BuildContext context, ChatController ctrl) {
    final theme = Theme.of(context);
    return Container(
      key: const Key('voice_mode_deck'),
      margin: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
      decoration: BoxDecoration(
        color: theme.colorScheme.surface.withValues(alpha: 0.92),
        borderRadius: BorderRadius.circular(28),
        border: Border.all(
          color: theme.colorScheme.primary.withValues(alpha: 0.55),
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _buildMicControls(context, ctrl),
          const SizedBox(width: 8),
          Text(
            ctrl.isListening ? 'Listening' : 'Hold / Tap Mic',
            style: theme.textTheme.labelMedium,
          ),
          if (ctrl.isStreaming || ctrl.isTtsPlaying) ...[
            const SizedBox(width: 12),
            FilledButton.tonalIcon(
              key: const Key('stop_button'),
              icon: const Icon(Icons.stop),
              label: const Text('Stop'),
              onPressed: ctrl.stopCurrentRequest,
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildMicControls(BuildContext context, ChatController ctrl) {
    return Row(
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
                    ? Theme.of(context).colorScheme.tertiary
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

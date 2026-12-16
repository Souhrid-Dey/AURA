import 'dart:convert';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/auth/user_preferences.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/models/protocol.dart';
import 'package:material_ui/material_ui.dart';

class PairingCardData {
  const PairingCardData({
    required this.serverUrl,
    required this.deviceToken,
    required this.caPem,
  });

  final String serverUrl;
  final String deviceToken;
  final String caPem;
}

/// Modal sheet storing endpoint URL, device Bearer token, pinned CA PEM, and
/// user experience defaults strictly in local secure storage.
class SettingsSheet extends StatefulWidget {
  const SettingsSheet({
    super.key,
    required this.tokenStore,
    this.preferencesStore,
  });

  final SecureTokenStore tokenStore;
  final UserPreferencesStore? preferencesStore;

  static PairingCardData parsePairingCardJson(String rawJson) {
    final decoded = jsonDecode(rawJson.trim());
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException('Pairing card must be a JSON object.');
    }
    final url = (decoded['server_url'] as String? ?? '').trim();
    final token = (decoded['device_token'] as String? ?? '').trim();
    final caPem = (decoded['ca_pem'] as String? ?? '').trim();
    if (url.isEmpty || token.isEmpty || caPem.isEmpty) {
      throw const FormatException(
        'Pairing card requires non-empty server_url, device_token, and ca_pem.',
      );
    }
    return PairingCardData(serverUrl: url, deviceToken: token, caPem: caPem);
  }

  @override
  State<SettingsSheet> createState() => _SettingsSheetState();
}

class _SettingsSheetState extends State<SettingsSheet> {
  final _urlController = TextEditingController();
  final _tokenController = TextEditingController();
  final _caController = TextEditingController();
  final _clientCertController = TextEditingController();
  final _clientKeyController = TextEditingController();
  bool _loading = true;
  String? _validationError;

  IoMode _defaultIoMode = IoMode.textText;
  ReasoningMode _defaultReasoningMode = ReasoningMode.auto;
  bool _defaultUseRag = true;
  bool _defaultUseWeb = false;
  bool _defaultToneEnabled = true;
  bool _defaultHeadphones = false;
  double _ttsSpeed = 1.0;
  bool _isDarkTheme = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    _urlController.text =
        await widget.tokenStore.readServerBaseUrl() ?? 'https://127.0.0.1:8443';
    _tokenController.text = await widget.tokenStore.readToken() ?? '';
    _caController.text = await widget.tokenStore.readPinnedCaPem() ?? '';
    _clientCertController.text = await widget.tokenStore.readClientCertPem() ?? '';
    _clientKeyController.text = await widget.tokenStore.readClientKeyPem() ?? '';
    final prefs = await widget.preferencesStore?.load();
    if (prefs != null) {
      _defaultIoMode = prefs.defaultIoMode;
      _defaultReasoningMode = prefs.defaultReasoningMode;
      _defaultUseRag = prefs.defaultUseRag;
      _defaultUseWeb = prefs.defaultUseWeb;
      _defaultToneEnabled = prefs.defaultToneEnabled;
      _defaultHeadphones = prefs.defaultHeadphonesFullDuplex;
      _ttsSpeed = prefs.ttsSpeed;
      _isDarkTheme = prefs.isDarkTheme;
    }
    if (mounted) {
      setState(() => _loading = false);
    }
  }

  Future<void> _save() async {
    final trimmedUrl = _urlController.text.trim();
    try {
      AppConfig.fromServerBaseUrl(
        trimmedUrl,
        allowInsecureLocalhost: trimmedUrl.startsWith('http://'),
      );
    } catch (err) {
      if (mounted) {
        setState(() => _validationError = err.toString());
      }
      return;
    }

    if (_validationError != null && mounted) {
      setState(() => _validationError = null);
    }

    await widget.tokenStore.writeServerBaseUrl(trimmedUrl);
    if (_tokenController.text.trim().isNotEmpty) {
      await widget.tokenStore.writeToken(_tokenController.text.trim());
    }
    await widget.tokenStore.writePinnedCaPem(_caController.text.trim());
    await widget.tokenStore.writeClientCertPem(_clientCertController.text.trim());
    await widget.tokenStore.writeClientKeyPem(_clientKeyController.text.trim());
    await widget.preferencesStore?.save(
      UserPreferences(
        defaultIoMode: _defaultIoMode,
        defaultReasoningMode: _defaultReasoningMode,
        defaultUseRag: _defaultUseRag,
        defaultUseWeb: _defaultUseWeb,
        defaultToneEnabled: _defaultToneEnabled,
        defaultHeadphonesFullDuplex: _defaultHeadphones,
        ttsSpeed: _ttsSpeed,
        isDarkTheme: _isDarkTheme,
      ),
    );
    if (mounted) {
      Navigator.of(context).pop(true);
    }
  }

  Future<void> _importPairingCardDialog() async {
    final jsonCtrl = TextEditingController();
    final card = await showDialog<PairingCardData>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Import Pairing Card JSON'),
        content: TextField(
          key: const Key('pairing_card_input'),
          controller: jsonCtrl,
          maxLines: 6,
          decoration: const InputDecoration(
            hintText: '{"server_url": "...", "device_token": "...", "ca_pem": "..."}',
            border: OutlineInputBorder(),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              try {
                final parsed = SettingsSheet.parsePairingCardJson(jsonCtrl.text);
                Navigator.of(ctx).pop(parsed);
              } catch (err) {
                ScaffoldMessenger.of(ctx).showSnackBar(
                  SnackBar(content: Text('Invalid Pairing Card: $err')),
                );
              }
            },
            child: const Text('Apply'),
          ),
        ],
      ),
    );
    jsonCtrl.dispose();
    if (card != null && mounted) {
      setState(() {
        _urlController.text = card.serverUrl;
        _tokenController.text = card.deviceToken;
        _caController.text = card.caPem;
      });
    }
  }

  @override
  void dispose() {
    _urlController.dispose();
    _tokenController.dispose();
    _caController.dispose();
    _clientCertController.dispose();
    _clientKeyController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        top: 16,
        bottom: MediaQuery.of(context).viewInsets.bottom + 16,
      ),
      child: _loading
          ? const SizedBox(
              height: 120,
              child: Center(child: CircularProgressIndicator()),
            )
          : SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    'AURA Connection & Security',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  OutlinedButton.icon(
                    key: const Key('import_pairing_card_button'),
                    onPressed: _importPairingCardDialog,
                    icon: const Icon(Icons.qr_code_scanner, size: 18),
                    label: const Text('Import Pairing Card JSON'),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    key: const Key('settings_url_input'),
                    controller: _urlController,
                    decoration: InputDecoration(
                      labelText: 'Server Base URL (https://10.100.0.1:8443)',
                      errorText: _validationError,
                      border: const OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _tokenController,
                    obscureText: true,
                    decoration: const InputDecoration(
                      labelText: 'Device Bearer Token (Keystore / DPAPI)',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _caController,
                    maxLines: 4,
                    decoration: const InputDecoration(
                      labelText: 'Pinned Private CA PEM (optional for localhost)',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    key: const Key('client_cert_input'),
                    controller: _clientCertController,
                    maxLines: 3,
                    decoration: const InputDecoration(
                      labelText: 'mTLS Client Certificate PEM (optional)',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    key: const Key('client_key_input'),
                    controller: _clientKeyController,
                    maxLines: 3,
                    decoration: const InputDecoration(
                      labelText: 'mTLS Client Private Key PEM (optional)',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  if (widget.preferencesStore != null) ...[
                    const SizedBox(height: 16),
                    Text(
                      'User Experience Defaults',
                      style: Theme.of(context).textTheme.titleSmall,
                    ),
                    const SizedBox(height: 8),
                    DropdownButtonFormField<IoMode>(
                      initialValue: _defaultIoMode,
                      decoration: const InputDecoration(
                        labelText: 'Default I/O Mode',
                        border: OutlineInputBorder(),
                      ),
                      items: IoMode.values
                          .map((m) => DropdownMenuItem(value: m, child: Text(m.label)))
                          .toList(),
                      onChanged: (v) {
                        if (v != null) setState(() => _defaultIoMode = v);
                      },
                    ),
                    const SizedBox(height: 10),
                    DropdownButtonFormField<ReasoningMode>(
                      initialValue: _defaultReasoningMode,
                      decoration: const InputDecoration(
                        labelText: 'Default Reasoning Mode',
                        border: OutlineInputBorder(),
                      ),
                      items: ReasoningMode.values
                          .map(
                            (r) => DropdownMenuItem(
                              value: r,
                              child: Text(r.name[0].toUpperCase() + r.name.substring(1)),
                            ),
                          )
                          .toList(),
                      onChanged: (v) {
                        if (v != null) setState(() => _defaultReasoningMode = v);
                      },
                    ),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Text('Voice Speed (${_ttsSpeed.toStringAsFixed(2)}x)'),
                        Expanded(
                          child: Slider(
                            value: _ttsSpeed,
                            min: 0.75,
                            max: 1.50,
                            divisions: 15,
                            onChanged: (v) => setState(() => _ttsSpeed = v),
                          ),
                        ),
                      ],
                    ),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Enable Vault RAG by default'),
                      value: _defaultUseRag,
                      onChanged: (v) => setState(() => _defaultUseRag = v),
                    ),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Enable Web Search by default'),
                      value: _defaultUseWeb,
                      onChanged: (v) => setState(() => _defaultUseWeb = v),
                    ),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Sentiment Tone Adaptation'),
                      value: _defaultToneEnabled,
                      onChanged: (v) => setState(() => _defaultToneEnabled = v),
                    ),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Headphones Full-Duplex'),
                      value: _defaultHeadphones,
                      onChanged: (v) => setState(() => _defaultHeadphones = v),
                    ),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Dark Theme'),
                      value: _isDarkTheme,
                      onChanged: (v) => setState(() => _isDarkTheme = v),
                    ),
                  ],
                  const SizedBox(height: 16),
                  FilledButton(
                    key: const Key('save_settings_button'),
                    onPressed: _save,
                    child: const Text('Save Secure Credentials & Defaults'),
                  ),
                  const SizedBox(height: 8),
                  TextButton.icon(
                    key: const Key('open_source_licenses_btn'),
                    onPressed: () => showLicensePage(
                      context: context,
                      applicationName: 'AURA',
                      applicationVersion: '0.3.0',
                    ),
                    icon: const Icon(Icons.description_outlined, size: 18),
                    label: const Text('Open Source Licenses'),
                  ),
                ],
              ),
            ),
    );
  }
}

import 'dart:async';

import 'package:aura_client/core/auth/token_store.dart';
import 'package:aura_client/core/auth/user_preferences.dart';
import 'package:aura_client/core/config/app_config.dart';
import 'package:aura_client/core/transport/rest_client.dart';
import 'package:aura_client/core/transport/ws_client.dart';
import 'package:aura_client/features/assets/asset_manager.dart';
import 'package:aura_client/features/chat/chat_controller.dart';
import 'package:aura_client/features/chat/chat_screen.dart';
import 'package:aura_client/features/sentiment/sentiment_classifier.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();

  final tokenStore = SecureTokenStore();
  final preferencesStore = UserPreferencesStore();
  final config = AppConfig.localDev();
  final wsClient = AuraWsClient(config: config, tokenStore: tokenStore);
  final restClient = AuraRestClient(config: config, tokenStore: tokenStore);
  final sentiment = SentimentClassifier();
  final assetManager = RuntimeAssetManager();
  final controller = ChatController(
    wsClient: wsClient,
    restClient: restClient,
    sentimentClassifier: sentiment,
    assetManager: assetManager,
    preferencesStore: preferencesStore,
  );
  unawaited(controller.loadUserPreferences());
  unawaited(controller.checkModelAssets());
  unawaited(controller.connectOnStartup());

  runApp(
    AuraApp(
      controller: controller,
      tokenStore: tokenStore,
      preferencesStore: preferencesStore,
    ),
  );
}

class AuraApp extends StatelessWidget {
  const AuraApp({
    super.key,
    required this.controller,
    required this.tokenStore,
    this.preferencesStore,
  });

  final ChatController controller;
  final SecureTokenStore tokenStore;
  final UserPreferencesStore? preferencesStore;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) => MaterialApp(
        title: 'AURA',
        theme: ThemeData(
          colorSchemeSeed: Colors.teal,
          brightness: Brightness.light,
          useMaterial3: true,
        ),
        darkTheme: ThemeData(
          colorSchemeSeed: Colors.teal,
          brightness: Brightness.dark,
          useMaterial3: true,
        ),
        themeMode: controller.isDarkTheme ? ThemeMode.dark : ThemeMode.light,
        home: ChatScreen(
          controller: controller,
          tokenStore: tokenStore,
          preferencesStore: preferencesStore,
        ),
      ),
    );
  }
}

import 'package:material_ui/material_ui.dart';

/// AURA Obsidian Purple / Black / Crisp White theme definitions.
abstract final class AuraTheme {
  static const Color obsidianBg = Color(0xFF090710);
  static const Color obsidianSurface = Color(0xFF130F21);
  static const Color obsidianSurfaceHigh = Color(0xFF1F1836);
  static const Color violetPrimary = Color(0xFF8B5CF6);
  static const Color orchidGlow = Color(0xFFC084FC);
  static const Color listeningCyan = Color(0xFF67E8F9);
  static const Color speakingMagenta = Color(0xFFE879F9);
  static const Color crispWhite = Color(0xFFF8F7FF);
  static const Color outlineDark = Color(0xFF3E3066);

  static const Color lightBg = Color(0xFFFAF8FF);
  static const Color lightSurface = Color(0xFFFFFFFF);
  static const Color lightSurfaceHigh = Color(0xFFF0EBFA);
  static const Color lightPrimary = Color(0xFF6D28D9);
  static const Color lightSecondary = Color(0xFF9333EA);
  static const Color lightInk = Color(0xFF140E24);
  static const Color outlineLight = Color(0xFFD4C5F2);

  static ThemeData dark() {
    const scheme = ColorScheme.dark(
      primary: violetPrimary,
      onPrimary: Colors.white,
      primaryContainer: Color(0xFF3B1F7A),
      onPrimaryContainer: crispWhite,
      secondary: orchidGlow,
      onSecondary: Color(0xFF140D24),
      secondaryContainer: Color(0xFF2B1B4D),
      onSecondaryContainer: crispWhite,
      tertiary: listeningCyan,
      onTertiary: obsidianBg,
      surface: obsidianSurface,
      onSurface: crispWhite,
      onSurfaceVariant: Color(0xFFC4B9E0),
      surfaceContainerHighest: obsidianSurfaceHigh,
      surfaceContainerHigh: Color(0xFF1A142D),
      surfaceContainer: obsidianSurface,
      outline: outlineDark,
      outlineVariant: Color(0xFF282042),
      error: Color(0xFFFB7185),
      onError: obsidianBg,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: scheme,
      scaffoldBackgroundColor: obsidianBg,
      canvasColor: obsidianBg,
      dividerColor: outlineDark,
      appBarTheme: const AppBarTheme(
        backgroundColor: Color(0xFF0E0A1B),
        foregroundColor: crispWhite,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
      ),
      cardTheme: CardThemeData(
        color: obsidianSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: Color(0xFF2D224D)),
        ),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: obsidianSurface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: const BorderSide(color: outlineDark),
        ),
      ),
      bottomSheetTheme: const BottomSheetThemeData(
        backgroundColor: obsidianSurface,
        surfaceTintColor: Colors.transparent,
      ),
      drawerTheme: const DrawerThemeData(
        backgroundColor: obsidianSurface,
        surfaceTintColor: Colors.transparent,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: const Color(0xFF151026),
        hintStyle: const TextStyle(color: Color(0xFF978AB8)),
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: outlineDark),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: outlineDark),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: violetPrimary, width: 1.5),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: obsidianSurfaceHigh,
        selectedColor: violetPrimary.withValues(alpha: 0.28),
        disabledColor: obsidianSurface,
        side: const BorderSide(color: outlineDark),
        labelStyle: const TextStyle(color: crispWhite, fontSize: 12),
        secondaryLabelStyle: const TextStyle(color: Colors.white, fontSize: 12),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    );
  }

  static ThemeData light() {
    const scheme = ColorScheme.light(
      primary: lightPrimary,
      onPrimary: Colors.white,
      primaryContainer: Color(0xFFEDE9FE),
      onPrimaryContainer: lightInk,
      secondary: lightSecondary,
      onSecondary: Colors.white,
      secondaryContainer: Color(0xFFF3E8FF),
      onSecondaryContainer: lightInk,
      tertiary: Color(0xFF0891B2),
      onTertiary: Colors.white,
      surface: lightSurface,
      onSurface: lightInk,
      onSurfaceVariant: Color(0xFF5A4E7A),
      surfaceContainerHighest: lightSurfaceHigh,
      surfaceContainerHigh: Color(0xFFF4F0FC),
      surfaceContainer: lightSurface,
      outline: outlineLight,
      outlineVariant: Color(0xFFE7DFF8),
      error: Color(0xFFBE123C),
      onError: Colors.white,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      colorScheme: scheme,
      scaffoldBackgroundColor: lightBg,
      canvasColor: lightBg,
      dividerColor: outlineLight,
      appBarTheme: const AppBarTheme(
        backgroundColor: lightSurface,
        foregroundColor: lightInk,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
      ),
      cardTheme: CardThemeData(
        color: lightSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: outlineLight),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: lightSurface,
        hintStyle: const TextStyle(color: Color(0xFF7C709B)),
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: outlineLight),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: outlineLight),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: lightPrimary, width: 1.5),
        ),
      ),
    );
  }
}

import 'package:flutter/material.dart';
import 'app_brand.dart';

ThemeData buildAtulTheme({required bool privateApp}) {
  final scheme = ColorScheme.fromSeed(
    seedColor: AppBrand.champagne,
    brightness: Brightness.light,
    surface: AppBrand.ivory,
  ).copyWith(
    primary: AppBrand.champagneDark,
    onPrimary: AppBrand.white,
    secondary: AppBrand.charcoal,
    onSecondary: AppBrand.white,
  );

  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: AppBrand.ivory,
    textTheme: const TextTheme(
      headlineLarge: TextStyle(color: AppBrand.charcoal, fontWeight: FontWeight.w700, letterSpacing: -0.5),
      headlineMedium: TextStyle(color: AppBrand.charcoal, fontWeight: FontWeight.w700),
      titleLarge: TextStyle(color: AppBrand.charcoal, fontWeight: FontWeight.w700),
      bodyLarge: TextStyle(color: AppBrand.charcoal, height: 1.45),
      bodyMedium: TextStyle(color: AppBrand.slate, height: 1.45),
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: AppBrand.ivory,
      foregroundColor: AppBrand.charcoal,
      elevation: 0,
      centerTitle: true,
    ),
    cardTheme: const CardThemeData(
      color: AppBrand.white,
      elevation: 2,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(AppBrand.radiusMd)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: AppBrand.white,
      contentPadding: const EdgeInsets.symmetric(
        horizontal: AppBrand.spaceMd,
        vertical: AppBrand.spaceMd,
      ),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(AppBrand.radiusMd)),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppBrand.radiusMd),
        borderSide: const BorderSide(color: Color(0xFFD8CFC1)),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppBrand.radiusMd),
        borderSide: const BorderSide(color: AppBrand.champagneDark, width: 2),
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        minimumSize: const Size.fromHeight(AppBrand.touchTarget),
        backgroundColor: AppBrand.champagneDark,
        foregroundColor: AppBrand.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppBrand.radiusMd)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(AppBrand.touchTarget),
        foregroundColor: AppBrand.charcoal,
        side: const BorderSide(color: AppBrand.champagneDark),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppBrand.radiusMd)),
      ),
    ),
  );
}

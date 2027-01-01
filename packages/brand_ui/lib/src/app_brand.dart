import 'package:flutter/material.dart';

abstract final class AppBrand {
  static const ivory = Color(0xFFFAF7F2);
  static const cream = Color(0xFFF3ECE1);
  static const champagne = Color(0xFFC8A96E);
  static const champagneDark = Color(0xFF9C7A45);
  static const charcoal = Color(0xFF23201D);
  static const slate = Color(0xFF5C564F);
  static const approved = Color(0xFF2E6F4E);
  static const pending = Color(0xFFB36B00);
  static const rejected = Color(0xFF9E2A2B);
  static const suspended = Color(0xFF6B6260);
  static const white = Color(0xFFFFFFFF);

  static const spaceXs = 4.0;
  static const spaceSm = 8.0;
  static const spaceMd = 16.0;
  static const spaceLg = 24.0;
  static const spaceXl = 32.0;
  static const radiusSm = 8.0;
  static const radiusMd = 14.0;
  static const radiusLg = 20.0;
  static const touchTarget = 48.0;
}

class BrandLogo extends StatelessWidget {
  const BrandLogo({super.key, this.height = 140, this.fit = BoxFit.contain});

  final double height;
  final BoxFit fit;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'Atul Molders and Rubber Casting logo',
      image: true,
      child: Image.asset(
        'assets/brand/atul_molders_primary_circular.png',
        package: 'brand_ui',
        height: height,
        fit: fit,
      ),
    );
  }
}

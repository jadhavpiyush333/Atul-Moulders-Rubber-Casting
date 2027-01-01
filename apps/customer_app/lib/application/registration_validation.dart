class RegistrationValidation {
  static const placeholders = {
    'abc',
    'xyz',
    'test',
    'demo',
    'unknown',
    'null',
    'na',
  };

  static String? customerName(String? value) {
    final text = _normalize(value);
    if (text.isEmpty) return 'This field is required';
    if (text.length < 2) return 'Enter a valid customer name';
    if (text.length > 120) return 'Customer name is too long';
    if (_unsafe(text)) return 'Customer name contains unsupported characters';
    if (!text.runes.any((r) => _isLetter(r))) {
      return 'Customer name must contain letters';
    }
    if (_placeholder(text) ||
        _repeated(text) ||
        _keyboard(text)) {
      return 'Enter a meaningful customer name';
    }
    return null;
  }

  static String? shopName(String? value) {
    final text = _normalize(value);
    if (text.isEmpty) return 'This field is required';
    if (text.length < 2) return 'Enter a valid shop name';
    if (text.length > 160) return 'Shop name is too long';
    if (_unsafe(text)) return 'Shop name contains unsupported characters';
    if (!text.runes.any((r) => _isLetter(r))) {
      return 'Shop name must contain meaningful text';
    }
    if (_placeholder(text) ||
        _repeated(text) ||
        _keyboard(text)) {
      return 'Enter a meaningful shop name';
    }
    return null;
  }

  static String? address(String? value) {
    final text = _normalize(value);
    if (text.isEmpty) return 'This field is required';
    if (text.length < 8) return 'Enter a more complete address';
    if (text.length > 250) return 'Address is too long';
    if (_unsafe(text)) return 'Address contains unsupported characters';
    if (_placeholder(text) ||
        _repeated(text) ||
        _keyboard(text)) {
      return 'Enter a meaningful location';
    }
    if (text.runes.where(_isLetter).length < 4) {
      return 'Address must include location information';
    }
    return null;
  }

  static String? pinCode(String? value) {
    final text = _normalize(value);
    if (text.isEmpty) return 'PIN code is required';
    if (!RegExp(r'^[1-9][0-9]{5}$').hasMatch(text)) {
      return 'Enter a valid 6-digit Indian PIN code';
    }
    if (text.split('').toSet().length == 1) {
      return 'Enter a valid PIN code';
    }
    return null;
  }

  static String _normalize(String? value) {
    var text = (value ?? '').trim().replaceAll(RegExp(r'\s+'), ' ');
    return text;
  }

  static bool _unsafe(String value) {
    for (final rune in value.runes) {
      if (rune >= 0x200B && rune <= 0x200F) return true;
      if (rune >= 0x202A && rune <= 0x202E) return true;
      if (rune >= 0x2060 && rune <= 0x2069) return true;
      if (rune == 0xFEFF || rune == 0x00AD || rune == 0x061C) return true;
      if (rune < 32 || rune == 127) return true;
    }
    return false;
  }

  static bool _isLetter(int rune) =>
      (rune >= 65 && rune <= 90) ||
      (rune >= 97 && rune <= 122) ||
      rune >= 0x0900;

  static String _compact(String value) =>
      value.toLowerCase().replaceAll(RegExp(r'[^a-z0-9\u0900-\u097f]'), '');

  static bool _placeholder(String value) =>
      placeholders.contains(_compact(value));

  static bool _repeated(String value) {
    final compact = _compact(value);
    if (RegExp(r'(.)\1{3,}', unicode: true).hasMatch(compact)) return true;
    final words = value.toLowerCase().split(RegExp(r'\s+'));
    return words.length >= 2 && words.toSet().length == 1;
  }

  static bool _keyboard(String value) {
    final compact = _compact(value);
    const patterns = [
      'qwerty',
      'qwertz',
      'asdf',
      'asdfgh',
      'zxcvb',
      '123456',
      '987654',
    ];
    return patterns.any(compact.contains);
  }
}

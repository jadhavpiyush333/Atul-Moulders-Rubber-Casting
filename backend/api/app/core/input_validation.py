import re
import unicodedata


PLACEHOLDER_WORDS = {
    "abc",
    "xyz",
    "test",
    "demo",
    "unknown",
    "null",
    "na",
    "n/a",
    "asdf",
}

KEYBOARD_PATTERNS = (
    "qwerty",
    "qwertz",
    "asdf",
    "asdfgh",
    "zxcvb",
    "zxcvbn",
    "123456",
    "987654",
    "1qaz",
    "2wsx",
)

INVISIBLE_FORMAT_RANGES = (
    (0x00AD, 0x00AD),
    (0x034F, 0x034F),
    (0x061C, 0x061C),
    (0x200B, 0x200F),
    (0x202A, 0x202E),
    (0x2060, 0x2064),
    (0x2066, 0x2069),
    (0xFEFF, 0xFEFF),
)


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value)
    normalized = normalized.strip()
    normalized = re.sub(r"[ \t\r\n\f\v\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+", " ", normalized)
    return normalized


def reject_unsafe_unicode(value: str) -> str:
    normalized = normalize_text(value)
    for char in normalized:
        codepoint = ord(char)
        category = unicodedata.category(char)
        if category in ("Cc", "Cs", "Co"):
            raise ValueError("contains unsupported control characters")
        if category == "Cf" and not unicodedata.name(char, "").startswith("VARIATION SELECTOR"):
            raise ValueError("contains unsupported formatting characters")
        if any(start <= codepoint <= end for start, end in INVISIBLE_FORMAT_RANGES):
            raise ValueError("contains unsupported invisible characters")
    return normalized


def compact_quality_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).lower()
    return "".join(char for char in normalized if char.isalnum())


def normalized_words(value: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", value).lower()
    return [word for word in re.findall(r"[^\W_]+", normalized, flags=re.UNICODE) if word]


def placeholder_detected(value: str) -> bool:
    compact = compact_quality_text(value)
    spaced = "".join(value.lower().split())
    compact_spaced = "".join(char for char in spaced if char.isalnum())
    return compact in PLACEHOLDER_WORDS or compact_spaced in PLACEHOLDER_WORDS


def repeated_char_or_word_detected(value: str) -> bool:
    compact = compact_quality_text(value)
    if re.search(r"(.)\1{3,}", compact, flags=re.UNICODE):
        return True
    if len(compact) >= 5:
        counts = {char: compact.count(char) for char in set(compact)}
        if len(counts) == 1:
            return True
        highest_ratio = max(counts.values()) / len(compact)
        if len(set(compact)) <= 2 and highest_ratio >= 0.75:
            return True

    words = normalized_words(value)
    if len(words) >= 2:
        unique_words = set(words)
        if len(unique_words) == 1:
            return True
    return False


def keyboard_pattern_detected(value: str) -> bool:
    compact = compact_quality_text(value)
    return any(pattern in compact for pattern in KEYBOARD_PATTERNS)


def suspicious_name_detected(value: str) -> bool:
    compact = compact_quality_text(value)
    if placeholder_detected(value):
        return True
    if repeated_char_or_word_detected(value):
        return True
    if keyboard_pattern_detected(value):
        return True
    if compact.isdigit():
        return True
    letters = sum(char.isalpha() for char in compact)
    digits = sum(char.isdigit() for char in compact)
    if digits and letters and letters <= 4 and digits >= 3:
        return True
    return False


def validate_name(value: str, *, field_label: str, min_length: int = 2, max_length: int = 120) -> str:
    normalized = reject_unsafe_unicode(value)
    if len(normalized) < min_length or len(normalized) > max_length:
        raise ValueError(f"{field_label} length is invalid")
    if not any(char.isalpha() for char in normalized):
        raise ValueError(f"{field_label} must contain letters")
    if suspicious_name_detected(normalized):
        raise ValueError(f"{field_label} appears to be invalid or placeholder text")
    return normalized


def validate_shop_name(value: str) -> str:
    normalized = reject_unsafe_unicode(value)
    if len(normalized) < 2 or len(normalized) > 160:
        raise ValueError("Shop name length is invalid")
    if not any(char.isalpha() for char in normalized):
        raise ValueError("Shop name must contain meaningful text")
    if placeholder_detected(normalized) or repeated_char_or_word_detected(normalized):
        raise ValueError("Shop name appears to be invalid or placeholder text")
    if keyboard_pattern_detected(normalized):
        raise ValueError("Shop name appears to contain a keyboard pattern")
    return normalized


def validate_address(value: str, *, max_length: int = 250) -> str:
    normalized = reject_unsafe_unicode(value)
    compact = compact_quality_text(normalized)
    if len(normalized) < 8 or len(normalized) > max_length:
        raise ValueError("Address length is invalid")
    if compact.isdigit():
        raise ValueError("Address must include meaningful location text")
    if placeholder_detected(normalized):
        raise ValueError("Address appears to be placeholder text")
    if repeated_char_or_word_detected(normalized):
        raise ValueError("Address appears to contain repeated spam")
    if keyboard_pattern_detected(normalized):
        raise ValueError("Address appears to contain a keyboard pattern")
    meaningful_letters = sum(char.isalpha() for char in normalized)
    if meaningful_letters < 4:
        raise ValueError("Address does not contain sufficient location information")
    return normalized


def validate_pin_code(value: str) -> str:
    pin = normalize_text(value)
    if not re.fullmatch(r"[1-9][0-9]{5}", pin):
        raise ValueError("PIN code must be a valid six-digit Indian PIN code")
    if len(set(pin)) == 1:
        raise ValueError("PIN code cannot use one repeated digit")
    if pin in {"123456", "234567", "345678", "456789", "567890", "987654", "876543"}:
        raise ValueError("PIN code uses an invalid repeated pattern")
    return pin

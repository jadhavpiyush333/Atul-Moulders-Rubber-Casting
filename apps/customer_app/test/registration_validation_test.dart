import 'package:flutter_test/flutter_test.dart';
import 'package:customer_app/application/registration_validation.dart';

void main() {
  group('customer name validation', () {
    test('accepts Indian, Hindi, initials and apostrophe names', () {
      for (final name in [
        'Ramesh Sharma',
        'रमेश शर्मा',
        'S. N. Iyer',
        "Anne-Marie O'Connor",
        '李 明',
      ]) {
        expect(RegistrationValidation.customerName(name), isNull);
      }
    });

    test('rejects placeholders, symbols and repeated spam', () {
      for (final name in [
        'abc',
        'x y z',
        'test test',
        'qwerty',
        '123456',
        'Aaaabbbb',
        'Ramesh\u200bSharma',
      ]) {
        expect(RegistrationValidation.customerName(name), isNotNull);
      }
    });
  });

  group('shop and address validation', () {
    test('accepts practical Indian business names', () {
      for (final name in [
        'Shree Ganesh Jewellers',
        'MFG Works',
        'मोहन ज्वेलर्स',
        'Atul 108',
      ]) {
        expect(RegistrationValidation.shopName(name), isNull);
      }
    });

    test('accepts urban and rural address formats', () {
      for (final address in [
        'Shop 12, Zaveri Bazaar',
        'House 7, Main Road, Jaipur',
        'Village Rampur, District Sikar',
        'मोहन गली, जयपुर',
      ]) {
        expect(RegistrationValidation.address(address), isNull);
      }
    });

    test('rejects invalid PIN patterns', () {
      expect(RegistrationValidation.pinCode('400002'), isNull);
      expect(RegistrationValidation.pinCode('111111'), isNotNull);
      expect(RegistrationValidation.pinCode('12345'), isNotNull);
      expect(RegistrationValidation.pinCode('000001'), isNotNull);
    });
  });
}

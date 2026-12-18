import unittest
from controllers.accounts import full_name


# Class | OOP inheritance. This class inherits assertion methods from unittest.TestCase.
class NameTests(unittest.TestCase):
    # Instance method | Checks spacing, accented letters and Nepali names.
    def test_letters_and_spaces(self):
        self.assertEqual(full_name("  Sayam   Sharma "), "Sayam Sharma")
        self.assertEqual(full_name("Jos\u00e9"), "Jos\u00e9")
        nepali = "\u0938\u0941\u0936\u093e\u0928\u094d\u0924"
        self.assertEqual(full_name(nepali), nepali)

    # Instance method | Checks that invalid names raise ValueError.
    def test_invalid_names(self):
        for name in ["", "  ", "123", "Sayam2", "A@B", "A-B", "A_B", "A\u0967", "X" * 81]:
            with self.subTest(name=name):
                self.assertRaises(ValueError, full_name, name)

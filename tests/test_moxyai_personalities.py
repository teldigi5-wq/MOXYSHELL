import unittest

from dataclasses import FrozenInstanceError

from moxyshell.services.moxyai.models import Personality

from moxyshell.services.moxyai.personalities import (
    PersonalityEngine,
    PersonalityProfile,
    PROFILES,
)


class PersonalityEngineTests(unittest.TestCase):

    def setUp(self):
        self.engine = PersonalityEngine(seed=42)

    def test_01_default_personality(self):
        self.assertEqual(
            self.engine.current, Personality.MOXY
        )

    def test_02_profile_count(self):
        self.assertEqual(len(PROFILES), 5)

    def test_03_profile_type(self):
        self.assertIsInstance(
            self.engine.profile, PersonalityProfile
        )

    def test_04_architect_switch(self):
        self.engine.set_personality("architect")
        self.assertEqual(
            self.engine.current, Personality.ARCHITECT
        )

    def test_05_sentinel_switch(self):
        self.engine.set_personality("sentinel")
        self.assertEqual(
            self.engine.current, Personality.SENTINEL
        )

    def test_06_explorer_switch(self):
        self.engine.set_personality("explorer")
        self.assertEqual(
            self.engine.current, Personality.EXPLORER
        )

    def test_07_nova_switch(self):
        self.engine.set_personality("nova")
        self.assertEqual(
            self.engine.current, Personality.NOVA
        )

    def test_08_enum_switch(self):
        self.engine.set_personality(Personality.NOVA)
        self.assertEqual(
            self.engine.current, Personality.NOVA
        )

    def test_09_case_insensitivity(self):
        self.engine.set_personality("ARCHITECT")
        self.assertEqual(
            self.engine.current, Personality.ARCHITECT
        )

    def test_10_whitespace_handling(self):
        self.engine.set_personality("  sentinel  ")
        self.assertEqual(
            self.engine.current, Personality.SENTINEL
        )

    def test_11_invalid_personality(self):
        with self.assertRaises(ValueError):
            self.engine.set_personality("unknown")

    def test_12_invalid_type(self):
        with self.assertRaises(TypeError):
            self.engine.set_personality(123)

    def test_13_empty_personality(self):
        with self.assertRaises(ValueError):
            self.engine.set_personality("")

    def test_14_failed_switch_preserves_state(self):
        self.engine.set_personality("nova")

        with self.assertRaises(ValueError):
            self.engine.set_personality("invalid")

        self.assertEqual(
            self.engine.current, Personality.NOVA
        )

    def test_15_reset(self):
        self.engine.set_personality("nova")
        self.engine.reset()

        self.assertEqual(
            self.engine.current, Personality.MOXY
        )

    def test_16_list_personalities(self):
        self.assertEqual(
            len(self.engine.list_personalities()), 5
        )

    def test_17_profile_lookup(self):
        profile = self.engine.get_profile("sentinel")

        self.assertEqual(
            profile.personality, Personality.SENTINEL
        )

        self.assertEqual(
            self.engine.current, Personality.MOXY
        )

    def test_18_greeting(self):
        self.assertIn(
            self.engine.greeting(),
            self.engine.profile.greetings
        )

    def test_19_introduction(self):
        self.assertIn(
            self.engine.introduction(),
            self.engine.profile.introductions
        )

    def test_20_fallback(self):
        self.assertIn(
            self.engine.fallback(),
            self.engine.profile.fallbacks
        )

    def test_21_farewell(self):
        self.assertIn(
            self.engine.farewell(),
            self.engine.profile.farewells
        )

    def test_22_response_formatting(self):
        result = self.engine.format_response(
            "Use mkdir to create a directory."
        )

        self.assertIn(
            "Use mkdir to create a directory.", result
        )

        self.assertIn(
            result.split("\n\n")[0],
            self.engine.profile.prefixes
        )

    def test_23_empty_response_rejection(self):
        with self.assertRaises(ValueError):
            self.engine.format_response("  ")

    def test_24_invalid_response_type(self):
        with self.assertRaises(TypeError):
            self.engine.format_response(123)

    def test_25_invalid_response_category(self):
        with self.assertRaises(ValueError):
            self.engine.choose("invalid")

    def test_26_no_immediate_repetition(self):
        previous = self.engine.greeting()

        for _ in range(20):
            current = self.engine.greeting()
            self.assertNotEqual(previous, current)
            previous = current

    def test_27_seeded_randomization(self):
        first = PersonalityEngine(seed=100)
        second = PersonalityEngine(seed=100)

        self.assertEqual(
            [first.greeting() for _ in range(10)],
            [second.greeting() for _ in range(10)]
        )

    def test_28_session_isolation(self):
        first = PersonalityEngine()
        second = PersonalityEngine()

        first.set_personality("nova")

        self.assertEqual(
            second.current, Personality.MOXY
        )

    def test_29_profile_immutability(self):
        with self.assertRaises(FrozenInstanceError):
            self.engine.profile.display_name = "Changed"

        with self.assertRaises(TypeError):
            PROFILES[Personality.MOXY] = None

    def test_30_all_profiles_complete(self):
        for profile in self.engine.list_personalities():

            with self.subTest(profile=profile.display_name):

                self.assertTrue(profile.description)

                for category in self.engine.RESPONSE_TYPES:
                    responses = getattr(profile, category)

                    self.assertGreaterEqual(
                        len(set(responses)), 2
                    )

                    self.assertTrue(
                        all(
                            isinstance(text, str)
                            and text.strip()
                            for text in responses
                        )
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)

from dataclasses import dataclass
from random import Random
from types import MappingProxyType

from moxyshell.services.moxyai.models import Personality


@dataclass(frozen=True)
class PersonalityProfile:

    personality: Personality
    display_name: str
    description: str
    greetings: tuple[str, ...]
    introductions: tuple[str, ...]
    prefixes: tuple[str, ...]
    fallbacks: tuple[str, ...]
    farewells: tuple[str, ...]


PROFILES = MappingProxyType({

    Personality.MOXY: PersonalityProfile(
        personality=Personality.MOXY,
        display_name="MOXY",
        description="Friendly general-purpose shell assistant.",
        greetings=(
            "Hello, explorer! What shall we build?",
            "Welcome back! Ready to explore?",
            "Hey there! Your virtual workspace awaits."
        ),
        introductions=(
            "I am Moxy, your offline simulated shell assistant.",
            "I am MoxyAI, a rule-based companion inside MOXYSHELL."
        ),
        prefixes=(
            "Here is what you need to know.",
            "Let's explore that.",
            "Here is a useful starting point."
        ),
        fallbacks=(
            "I did not recognize that request. Try asking about shell commands.",
            "Could you rephrase that? My offline knowledge is limited."
        ),
        farewells=(
            "See you, explorer!",
            "Keep exploring. Goodbye!"
        )
    ),

    Personality.ARCHITECT: PersonalityProfile(
        personality=Personality.ARCHITECT,
        display_name="ARCHITECT",
        description="Technical engineering and structured problem solving.",
        greetings=(
            "Architect online. Define your objective.",
            "Engineering workspace ready.",
            "Ready to analyze your next problem."
        ),
        introductions=(
            "I am Architect, a simulated engineering assistant.",
            "My role is to explain technical concepts using structured responses."
        ),
        prefixes=(
            "Technical overview:",
            "Recommended approach:",
            "Implementation guidance:"
        ),
        fallbacks=(
            "Insufficient information. Specify the technical objective.",
            "No matching knowledge entry. Provide a more specific request."
        ),
        farewells=(
            "Engineering session complete.",
            "Document your progress. See you next time."
        )
    ),

    Personality.SENTINEL: PersonalityProfile(
        personality=Personality.SENTINEL,
        display_name="SENTINEL",
        description="Security, privacy and defensive engineering.",
        greetings=(
            "Sentinel online. Security awareness enabled.",
            "Ready to discuss defensive engineering.",
            "Welcome. Protect your data and verify your assumptions."
        ),
        introductions=(
            "I am Sentinel, a simulated security-focused assistant.",
            "I provide offline security guidance, not live security monitoring."
        ),
        prefixes=(
            "Security perspective:",
            "Consider the following carefully:",
            "Verification guidance:"
        ),
        fallbacks=(
            "Request not recognized. Avoid sharing sensitive information.",
            "Unable to classify the request. Please clarify your objective."
        ),
        farewells=(
            "Stay vigilant. Session complete.",
            "Protect your workspace. Goodbye."
        )
    ),

    Personality.EXPLORER: PersonalityProfile(
        personality=Personality.EXPLORER,
        display_name="EXPLORER",
        description="Discovery, curiosity and practical learning.",
        greetings=(
            "Explorer online. What shall we discover?",
            "A new adventure awaits inside the shell.",
            "Welcome! Pick a direction and start exploring."
        ),
        introductions=(
            "I am Explorer, your simulated learning companion.",
            "I help you discover the capabilities of MOXYSHELL."
        ),
        prefixes=(
            "Here is something worth discovering:",
            "Try exploring this approach:",
            "Your next discovery:"
        ),
        fallbacks=(
            "Uncharted territory! Try a more specific question.",
            "I have not mapped that topic yet. Try asking about MOXYSHELL."
        ),
        farewells=(
            "Until the next discovery!",
            "Keep your curiosity alive. Goodbye!"
        )
    ),

    Personality.NOVA: PersonalityProfile(
        personality=Personality.NOVA,
        display_name="NOVA",
        description="Productivity, discipline and focused progress.",
        greetings=(
            "Nova online. What is today's objective?",
            "Ready to turn ideas into progress.",
            "Welcome back. Let's make this session count."
        ),
        introductions=(
            "I am Nova, a simulated productivity companion.",
            "I help you approach learning with focus and practical goals."
        ),
        prefixes=(
            "Focus on this next step:",
            "Turn this knowledge into action:",
            "Your practical starting point:"
        ),
        fallbacks=(
            "Let's clarify the goal and try again.",
            "Choose a specific task so we can move forward."
        ),
        farewells=(
            "Progress recorded. Keep moving forward.",
            "Rest, recharge and return with purpose."
        )
    ),
})


class PersonalityEngine:

    RESPONSE_TYPES = (
        "greetings",
        "introductions",
        "prefixes",
        "fallbacks",
        "farewells"
    )

    def __init__(self, personality=Personality.MOXY, seed=None):

        self._random = Random(seed)
        self._personality = self.resolve(personality)
        self._last_choices = {}

    @staticmethod
    def resolve(value):

        if isinstance(value, Personality):
            return value

        if not isinstance(value, str):
            raise TypeError(
                "Personality must be a string or Personality"
            )

        try:
            return Personality(value.strip().lower())

        except ValueError:
            available = ", ".join(
                item.value for item in Personality
            )

            raise ValueError(
                f"Unknown personality. Available: {available}"
            ) from None

    @property
    def current(self):
        return self._personality

    @property
    def profile(self):
        return PROFILES[self._personality]

    def set_personality(self, personality):

        resolved = self.resolve(personality)

        self._personality = resolved

        return self.profile

    def reset(self):
        return self.set_personality(Personality.MOXY)

    def get_profile(self, personality=None):

        if personality is None:
            return self.profile

        return PROFILES[self.resolve(personality)]

    def list_personalities(self):
        return tuple(PROFILES.values())

    def choose(self, response_type):

        if response_type not in self.RESPONSE_TYPES:
            raise ValueError("Unknown response type")

        options = getattr(
            self.profile,
            response_type
        )

        key = (self.current, response_type)

        previous = self._last_choices.get(key)

        candidates = tuple(
            option for option in options
            if option != previous
        )

        selected = self._random.choice(
            candidates or options
        )

        self._last_choices[key] = selected

        return selected

    def greeting(self):
        return self.choose("greetings")

    def introduction(self):
        return self.choose("introductions")

    def fallback(self):
        return self.choose("fallbacks")

    def farewell(self):
        return self.choose("farewells")

    def format_response(self, text):

        if not isinstance(text, str):
            raise TypeError("Response must be a string")

        if not text.strip():
            raise ValueError("Response cannot be empty")

        prefix = self.choose("prefixes")

        return f"{prefix}\n\n{text.strip()}"

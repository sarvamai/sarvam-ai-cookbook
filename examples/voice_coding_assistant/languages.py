"""The programming languages the assistant can generate code in."""

import re

# name -> (how a prompt refers to it, default file name)
# Prompts are checked in this order. Go is last because "go" is also an everyday
# English word, so any other language the prompt names should win.
LANGUAGES = {
    "Java": (r"java(?! ?script)", "Main.java"),
    "Python": (r"python|fastapi|django|flask", "main.py"),
    "C++": (r"c\+\+|cpp|c plus plus", "main.cpp"),
    "C#": (r"c#|c sharp", "Program.cs"),
    "JavaScript": (r"java ?script|js", "main.js"),
    "TypeScript": (r"type ?script", "main.ts"),
    "Rust": (r"rust", "main.rs"),
    "PHP": (r"php", "index.php"),
    "Go": (r"go|golang", "main.go"),
}

DEFAULT_LANGUAGE = "Java"


def detect_language(prompt: str) -> str:
    """Return the language named in the prompt, or DEFAULT_LANGUAGE if there is none."""

    for language, (pattern, _) in LANGUAGES.items():
        # Only a-z counts as part of a word, so "json" is not "js", while "python3"
        # and a name with an Indic suffix attached ("pythonல்") still match.
        if re.search(rf"(?<![a-z])(?:{pattern})(?![a-z])", prompt.lower()):
            return language

    return DEFAULT_LANGUAGE


def file_name(language: str, code: str) -> str:
    """Return the name to save the generated code under."""

    if language == "Java":
        # javac rejects a public type whose file has a different name.
        public_type = re.search(
            r"^public (?:[\w-]+ )*(?:class|interface|enum|record) (\w+)",
            code,
            re.MULTILINE,
        )
        if public_type:
            return f"{public_type.group(1)}.java"

    return LANGUAGES[language][1]

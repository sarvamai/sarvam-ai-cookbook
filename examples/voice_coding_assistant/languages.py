"""The programming languages the assistant can generate code in."""

import re

# name -> (how a prompt refers to it, default file name)
# Prompts are checked in this order. Go is last because "go" is also an everyday
# English word, so any other language the prompt names should win.
LANGUAGES = {
    "Java": (r"java(?! ?script)", "Main.java"),
    "Python": (r"python", "main.py"),
    "C++": (r"c\+\+|cpp|c plus plus", "main.cpp"),
    "C#": (r"c#|c sharp", "Program.cs"),
    "JavaScript": (r"java ?script|js", "main.js"),
    "TypeScript": (r"type ?script", "main.ts"),
    "Rust": (r"rust", "main.rs"),
    "PHP": (r"php", "index.php"),
    # "go" alone is an everyday word ("a button to go back"), so only count it
    # when it is clearly the language: "golang", "in Go", "Go code", "Go server".
    "Go": (
        r"golang|(?:in|using|with) go"
        r"|go (?:lang|language|code|program|function|server|app|api|module|struct|routine)s?",
        "main.go",
    ),
}

# Frameworks and tools that imply a language. These are checked only when the
# prompt names no language, so "a React component in TypeScript" stays TypeScript.
# Spoken requests are often transcribed with spaces ("fast API"), so allow them.
FRAMEWORKS = {
    "Java": r"spring(?: ?boot)?",
    "Python": r"fast ?api|django|flask",
    "JavaScript": r"react|node|express|next ?js|vue|angular",
}

DEFAULT_LANGUAGE = "Java"


def detect_language(prompt: str) -> str:
    """Return the language the prompt names, else one a framework it names implies,
    else DEFAULT_LANGUAGE."""

    prompt = prompt.lower()
    names = {language: pattern for language, (pattern, _) in LANGUAGES.items()}

    for patterns in (names, FRAMEWORKS):
        for language, pattern in patterns.items():
            # Only a-z counts as part of a word, so "json" is not "js", while "python3"
            # and a name with an Indic suffix attached ("pythonல்") still match.
            if re.search(rf"(?<![a-z])(?:{pattern})(?![a-z])", prompt):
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

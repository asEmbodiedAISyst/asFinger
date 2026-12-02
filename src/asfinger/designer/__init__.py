"""From words to a tool: a language model fills in a small brief (catalog picks and bounded numbers), and the
generator builds it and checks it. The model never draws geometry of the standard parts.

    from asfinger.designer import design, from_env
    result = design('a soup spoon for the UR5e', from_env(), 'out/spoon')

    asfinger design "a soup spoon for the UR5e" -o out/spoon

Modules: catalog (what can be chosen), heads (the tool heads, in the config language), brief (the reply of the model
and how it becomes a config), rules (what a design must pass), prompt (the text for the model), llm (the models),
loop (the rounds), render (pictures), cli.
"""

from .brief import to_model, validate
from .llm import Anthropic, LLMError, Manual, OpenAICompatible, Scripted, from_env
from .loop import build_brief, design, resume

__all__ = [
    'Anthropic',
    'LLMError',
    'Manual',
    'OpenAICompatible',
    'Scripted',
    'build_brief',
    'design',
    'from_env',
    'resume',
    'to_model',
    'validate',
]

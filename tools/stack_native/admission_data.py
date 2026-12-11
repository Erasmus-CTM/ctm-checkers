"""Generate the pin-bound data for the shared JS expression admission.

Run after stack_input_data.py. This is a build/development tool; consumers
need neither Python nor SymPy to load the generated admission module.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from ctm_checkers.stack import expressions as grammar, stack_data, stack_forbidden_data, stack_protected_data, stack_units_data, unsafe_words

TARGET = ROOT / 'src/ctm_checkers/stack/admission-data.json'


def generated():
    data = {'schema': 1, 'stackCommit': stack_data.STACK_COMMIT,
            'limits': {name: getattr(grammar, name) for name in
                       ('MAX_CHARS', 'MAX_TOKENS', 'MAX_DEPTH', 'MAX_DIGITS')},
            'functions': sorted(grammar._AUTHOR_FUNCTIONS),
            'arcSynonyms': sorted(grammar.INVERSE_TRIG_SYNONYMS),
            'logic': grammar.LOGIC_OPERATORS,
            'logicPrecedence': grammar.LOGIC_PRECEDENCE}
    for name in ('READABLE', 'UNREADABLE', 'CALLABLE', 'FORBIDDEN_FUNCTIONS', 'TRIG_FUNCTIONS',
                 'GLOBALLY_FORBIDDEN', 'VARIABLES', 'FUNCTIONS', 'REPLACEMENTS', 'PROTECTED_VARIABLES', 'PROTECTED_FUNCTIONS'):
        module = (stack_protected_data if name.startswith('PROTECTED')
                  else stack_forbidden_data if name == 'FORBIDDEN_FUNCTIONS' else stack_data)
        value = getattr(module, name)
        data[name] = sorted(value) if isinstance(value, frozenset) else value
    data['UNSAFE_WORDS'] = sorted(unsafe_words.UNSAFE_WORDS)
    # The units of a units input (stack_cas_casstring_units): the order of the arrays is the order in which STACK lists the spellings of a unit.
    data['UNITS'] = {'prefixes': list(stack_units_data.PREFIXES), 'units': list(stack_units_data.UNITS),
                     'nonPrefix': list(stack_units_data.NON_PREFIX_UNITS),
                     'synonyms': {key: list(words) for key, words in stack_units_data.SYNONYMS.items()}}
    return json.dumps(data, ensure_ascii=True, indent=2) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    options = parser.parse_args()
    text = generated()
    if options.check:
        if TARGET.read_text(encoding='utf-8') != text:
            parser.exit(1, 'Shared admission data is stale; run tools/stack_native/admission_data.py\n')
    else:
        TARGET.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()

# SPDX-License-Identifier: AGPL-3.0-or-later AND GPL-3.0-or-later
"""STACK's data for scientific units (S-13).

This is data of STACK (https://github.com/maths/moodle-qtype_stack), commit 33383047af39:
stack/cas/casstring.units.class.php (the prefixes, the units, the units without
a prefix and the synonyms), changed into Python literals (one entry a line) by
tools/stack_native/stack_input_data.py of ctm-checkers (first generated on 21 October
2026); do not edit.

Copyright of STACK: the University of Edinburgh (Chris Sangwin and others), Aalto
University and the other contributors named in STACK's doc/en/About/Credits.md.
The header of that PHP file says: GNU General Public License, either version 3 or (at
your option) any later version; the text is in the STACK wheel,
ctm_checkers_stack-*.dist-info/licenses/GPL-3.0-STACK.txt, and in the repository,
tests/stack/native_compliance/COPYING.txt.

This module is part of ctm-checkers and holds data of STACK. It is licensed
AGPL-3.0-or-later AND GPL-3.0-or-later: the terms of both licences apply (LICENSE and
the GPL text named above). NOTICE lists the STACK files it comes from."""

STACK_COMMIT = '33383047af39c204bf4442802a058f8b918b2b1b'

# The prefixes (supportedprefix), the units that take a prefix (supportedunits) and the units that do not (nonprefixunits), by their code,
# in the order of the PHP arrays; stack_cas_casstring_units::get_permitted_units is every prefix and unit together, then the others.
PREFIXES = (
    'y',
    'z',
    'a',
    'f',
    'p',
    'n',
    'u',
    'm',
    'c',
    'd',
    'da',
    'h',
    'k',
    'M',
    'G',
    'T',
    'P',
    'E',
    'Z',
    'Y',
)
UNITS = (
    'm',
    'l',
    'L',
    'g',
    't',
    's',
    'h',
    'Hz',
    'Bq',
    'cd',
    'N',
    'Pa',
    'cal',
    'Cal',
    'Btu',
    'eV',
    'J',
    'W',
    'Wh',
    'A',
    'ohm',
    'Omega',
    'C',
    'V',
    'F',
    'S',
    'Wb',
    'T',
    'H',
    'Gy',
    'rem',
    'Sv',
    'lx',
    'lm',
    'mol',
    'M',
    'kat',
    'rad',
    'sr',
    'K',
    'VA',
    'eV',
    'Ci',
)
NON_PREFIX_UNITS = (
    'min',
    'amu',
    'u',
    'mmHg',
    'bar',
    'ha',
    'cc',
    'gal',
    'mbar',
    'atm',
    'torr',
    'rev',
    'deg',
    'rpm',
    'au',
    'Da',
    'Np',
    'B',
    'dB',
    'day',
    'year',
    'hp',
    'in',
    'ft',
    'yd',
    'mi',
    'lb',
    'dpt',
)

# The words that students are likely to use for a unit (unitsynonyms): the unit and the words (find_units_synonyms).
SYNONYMS = {
    'mol': ('mols', 'moles', 'mole'),
    'kat': ('kats', 'katal', 'katals'),
    'rad': ('radian', 'radians'),
    'torr': ('tor', 'tors', 'torrs'),
    'amu': ('amus', 'dalton'),
    'cc': ('ccm',),
    'Hz': ('hz',),
    'h': ('hr', 'hours'),
    'day': ('days',),
}

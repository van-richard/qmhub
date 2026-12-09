from string import Template
import re


template = """\
&qmmm
${options}\
 maxcyc = 0,
 verbosity = 4,
 /
"""


default_options = {
    "qm_theory": "pm3",
    "qmmm_int": "1",
}


def _qm_theory_literal(value):
    """Serialize the character namelist value without changing other controls."""

    if not isinstance(value, str):
        raise ValueError("SQM qm_theory must be a nonempty character value.")
    value = value.strip()
    # Keep valid Fortran quoting, including doubled quote escapes. Reject
    # trailing namelist text rather than allowing it to become extra controls.
    if re.fullmatch(r"'(?:[^'\r\n]|'')+'|\"(?:[^\"\r\n]|\"\")+\"", value):
        return value
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_+().-]*", value):
        raise ValueError("Invalid SQM qm_theory character value or quoting.")
    # GNU Fortran requires quotes here; bare PM6 is read as namelist syntax.
    return f"'{value}'"


def get_qm_template(options):

    options = options or default_options
    options = "".join(
        f" {key} = {_qm_theory_literal(value) if key.lower() == 'qm_theory' else value},\n"
        for key, value in options.items()
    )

    return Template(template).safe_substitute(options=options)

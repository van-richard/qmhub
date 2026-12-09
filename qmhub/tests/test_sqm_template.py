"""SQM input serialization without invoking a QM calculation."""

import copy

import numpy as np
import pytest

from qmhub.qmtools.sqm import SQM
from qmhub.qmtools.templates.sqm import default_options, get_qm_template
from qmhub.utils.darray import DependArray


@pytest.mark.parametrize("method", ["pm6", "PM3", "PM3-PDDG", "DFTB3", "PM6-DH+"])
def test_bare_qm_theory_is_a_fortran_character_literal(method):
    assert f" qm_theory = '{method}',\n" in get_qm_template({"qm_theory": method})


@pytest.mark.parametrize("method", ["'pm6'", '"PM6"', "'A''B'", '"A""B"'])
def test_existing_fortran_quoting_is_preserved(method):
    assert f" qm_theory = {method},\n" in get_qm_template({"qm_theory": method})


@pytest.mark.parametrize("method", ["", " ", "'pm6", '"pm6\'', "pm6'", "pm6, scfconv=1", "pm6\n/", "'pm6', scfconv=1", None, 6])
def test_malformed_qm_theory_is_rejected(method):
    with pytest.raises(ValueError, match="qm_theory"):
        get_qm_template({"qm_theory": method})


def test_numeric_controls_and_caller_options_remain_unchanged():
    options = {"qm_theory": "pm6", "qmmm_int": "1", "scfconv": "1.d-8", "maxcyc": "0", "tight_p_conv": ".true."}
    original = copy.deepcopy(options)
    text = get_qm_template(options)
    assert options == original
    for key, value in options.items():
        if key != "qm_theory":
            assert f" {key} = {value},\n" in text
    assert text == get_qm_template(options)


def test_default_method_is_quoted_without_mutating_defaults():
    original = default_options.copy()
    assert " qm_theory = 'pm3',\n" in get_qm_template(None)
    assert default_options == original


def test_actual_sqm_input_has_quoted_method_and_unchanged_geometry(tmp_path):
    positions = np.array([[0., .7], [0., 0.], [0., 0.]])
    external = np.array([[2.], [.5], [-.2]])
    options = {"qm_theory": "pm6", "scfconv": "1.d-8", "qmmm_int": "1"}
    original = options.copy()
    sqm = SQM(DependArray(positions.copy()), DependArray(np.array([1, 1])),
              DependArray(external.copy()), DependArray(np.array([.2])),
              charge=0, mult=1, cwd=tmp_path, options=options)
    before = sqm.options.copy()
    sqm.gen_input()
    text = (tmp_path / "sqm.inp").read_text()
    assert " qm_theory = 'pm6',\n" in text
    assert " scfconv = 1.d-8,\n" in text
    assert options == original
    assert sqm.options["qm_theory"] == before["qm_theory"] == "pm6"
    qm_rows = text.split(" /\n", 1)[1].split("#EXCHARGES", 1)[0].splitlines()
    np.testing.assert_array_equal(np.array([list(map(float, row.split()[2:])) for row in qm_rows]), positions.T)
    mm_rows = text.split("#EXCHARGES\n", 1)[1].split("#END", 1)[0].splitlines()
    np.testing.assert_array_equal(np.array([list(map(float, row.split()[2:])) for row in mm_rows]), [[2., .5, -.2, .2]])

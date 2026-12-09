"""Compact switching support and complete synthetic-backend response checks."""

import warnings

import numpy as np
import pytest

from qmhub.electools.elec_near import ElecNear
from qmhub.electools.switching import get_scaling_factor_lrec, get_scaling_factor_gradient_lrec
from qmhub.model import Model
from qmhub.units import CODATA08_BOHR_TO_A as BOHR
from qmhub.utils.darray import DependArray


def test_lrec_preserves_old_interior_values_and_gradients_to_roundoff():
    distance = np.r_[np.linspace(.8, 9.9, 1001), 9.999, 9.99999]
    ratio = 1-distance/10.
    old_value = 1-(2*ratio**3-3*ratio**2+1)**2
    direction = np.ones((3, 2, len(distance)))
    old_gradient = -12*ratio*(2*ratio**3-3*ratio**2+1)*distance/100.*direction
    np.testing.assert_allclose(get_scaling_factor_lrec(distance, cutoff=10.), old_value, rtol=0., atol=8.e-16)
    np.testing.assert_array_equal(get_scaling_factor_gradient_lrec(distance, direction, cutoff=10.), old_gradient)


def test_lrec_is_exactly_zero_at_and_beyond_cutoff():
    distance = np.array([10., np.nextafter(10., np.inf), 10.0001, 10.1, 11., 100.])
    np.testing.assert_array_equal(get_scaling_factor_lrec(distance, cutoff=10.), np.zeros(len(distance)))
    gradient = get_scaling_factor_gradient_lrec(distance, np.ones((3, 2, len(distance))), cutoff=10.)
    np.testing.assert_array_equal(gradient, np.zeros_like(gradient))


def test_lrec_tiny_inside_weights_remain_positive_and_differentiate():
    distance = np.array([.81, 2., 7.5, 9.9, 9.99999, np.nextafter(10., 0.)])
    assert np.all(get_scaling_factor_lrec(distance, cutoff=10.) > 0.)
    selected = distance[:-1]
    h = 1.e-7
    numeric = (get_scaling_factor_lrec(selected+h, cutoff=10.)-
               get_scaling_factor_lrec(selected-h, cutoff=10.))/(2*h)
    analytic = get_scaling_factor_gradient_lrec(selected, np.ones((3, 2, len(selected))), cutoff=10.)[0, 0]
    np.testing.assert_allclose(numeric, analytic, rtol=2.e-6, atol=2.e-9)


def test_final_mask_uses_the_true_zero_support_and_does_not_mutate_inputs():
    distances = np.array([9., 9.99999, 9.999999, 10., 10.01])
    buffered = np.array([False, True, True, True, True, True, False])
    original = buffered.copy()
    mask = ElecNear._get_near_field_mask(distances, buffered, cutoff=10., switching_type='lrec')
    np.testing.assert_array_equal(mask, [False, True, True, True, False, False, False])
    np.testing.assert_array_equal(ElecNear._get_dij_min(distances, 10., switching_type='lrec'), distances[:3])
    np.testing.assert_array_equal(buffered, original)


@pytest.mark.parametrize("switching_type", [None, 'shift', 'switch', 'SHIFT'])
def test_non_lrec_and_legacy_private_selection_are_unchanged(switching_type):
    distance = np.array([9., 9.99999, 9.999999, 10., 10.01])
    mask = np.ones(len(distance), dtype=bool)
    np.testing.assert_array_equal(ElecNear._get_near_field_mask(distance, mask, cutoff=10., switching_type=switching_type),
                                  distance < 10.-1.e-5)
    np.testing.assert_array_equal(ElecNear._get_dij_min(distance, 10., switching_type=switching_type), distance[:1])


def test_zero_weight_column_and_site_order_leave_projection_unchanged():
    tensor = np.array([[1., .4, .3, .8], [.2, 1.2, .7, .6]])
    weights = np.array([.8, .4, .2, 0.])
    residual = np.array([.3, -.2])
    source = np.array([.2, .1, -.4, .9])
    def project(t, w, q):
        return (np.linalg.pinv(t*w, rcond=1.e-8)@residual+q)*w
    expected = project(tensor[:, :3], weights[:3], source[:3])
    full = project(tensor, weights, source)
    np.testing.assert_allclose(full[:3], expected, rtol=0., atol=2.e-15)
    assert full[-1] == 0.
    order = np.array([3, 1, 0, 2])
    np.testing.assert_allclose(project(tensor[:, order], weights[order], source[order])[np.argsort(order)],
                               full, rtol=0., atol=2.e-15)


def _fixture(target):
    qm = np.array([[-.5, .5, 0.], [0., 0., .4], [0., 0., 0.]])
    lo, hi = 9., 12.
    for _ in range(65):
        x = (lo+hi)/2
        inverse = 1/np.linalg.norm(np.array([x, .1, .2])[:, None]-qm, axis=0)
        a = 500*inverse
        distance = 500/(a.max()+np.log(np.exp(a-a.max()).sum()))
        if distance < target:
            lo = x
        else:
            hi = x
    mm = np.array([[2., -2., .5, 0., -1., (lo+hi)/2], [1., 1., -2., 2., -1., .1], [0., .2, .5, 1., 2., .2]])
    return np.hstack((qm, mm))


def _probe_result(positions):
    # An off-nuclear point probe avoids making this merely a fitted-node test.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="invalid value encountered in multiply", category=RuntimeWarning)
        model = Model(DependArray(positions[:, :3].copy()), DependArray(positions.copy()),
                      DependArray(np.zeros(3)), DependArray(np.r_[np.zeros(3), [.2, -.3, .15, .25, -.1, .8]]),
                      DependArray(np.zeros((3, 3))), qm_total_charge=0,
                      switching_type="lrec", cutoff=10., swdist=7.5, pbc=False)
        mm = np.asarray(model.elec.embedding_mm_positions)
        charges = np.asarray(model.elec.embedding_mm_charges)
        vector = mm-(positions[:, 0]+np.array([.37, .18, .22]))[:, None]
        distance = np.linalg.norm(vector, axis=0)
        potential = BOHR/distance
        derivative = -BOHR**2*vector/distance**3
        qm_gradient = np.zeros((3, 3)); qm_gradient[:, 0] = -(derivative@charges)
        model.get_result("probe", DependArray(np.array(charges@potential)), DependArray(qm_gradient),
                         DependArray(np.vstack((potential, derivative))))
        return (float(np.asarray(model.probe.energy).item()), np.array(model.probe.energy_gradient),
                int(np.asarray(model.elec.near_field.near_field_mask).sum()))


@pytest.mark.parametrize("target", [9.8, 9.99999, 10.])
def test_complete_synthetic_response_at_interior_old_trim_and_true_cutoff(target):
    positions = _fixture(target)
    _, analytic, count = _probe_result(positions)
    if target == 9.99999:
        assert count == 6
    for atom, axis in ((0, 0), (2, 1), (3, 0), (8, 0)):
        derivatives = []
        for h in (1.e-4, 5.e-5):
            plus, minus = positions.copy(), positions.copy()
            plus[axis, atom] += h*BOHR; minus[axis, atom] -= h*BOHR
            derivatives.append((_probe_result(plus)[0]-_probe_result(minus)[0])/(2*h))
        assert abs(derivatives[-1]-analytic[axis, atom]) < 1.e-8
        assert abs(derivatives[-1]-derivatives[0])/3 < 1.e-8

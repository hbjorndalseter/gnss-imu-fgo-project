import gtsam
import numpy as np
import pytest

from gnss_imu_fgo.estimation.marginals import pose_covariances, qr_covariance


def test_qr_matches_analytic_covariance_without_normal_equation_inverse():
    a = np.array([[2.0, 1.0, 0.0], [0.0, 3.0, 1.0], [0.0, 0.0, 4.0], [1.0, 0.0, 1.0]])
    covariance, report = qr_covariance(a)
    np.testing.assert_allclose((a.T @ a) @ covariance, np.eye(3), atol=1e-14)
    assert report["numerical_rank"] == 3
    assert report["triangular_inverse_residual_inf"] < 1e-14


def test_strong_scaling_and_correlations_preserve_covariance():
    # Known triangular inverse with coupling, spanning 1e5 in singular scales.
    a = np.array([[1e-2, 2.0, 3.0], [0.0, 10.0, 5.0], [0.0, 0.0, 1000.0]])
    expected_inverse = np.linalg.solve(a, np.eye(3))
    covariance, report = qr_covariance(a)
    np.testing.assert_allclose(covariance, expected_inverse @ expected_inverse.T, rtol=1e-12)
    assert report["condition_number"] > 1e5


@pytest.mark.parametrize(
    "a",
    [
        np.ones((4, 2)),
        np.zeros((3, 2)),
        np.array([[1.0, np.nan], [0.0, 1.0]]),
        np.ones((2, 3)),
        np.eye(257),
    ],
)
def test_invalid_rank_nonfinite_and_unbounded_graphs_are_rejected(a):
    with pytest.raises(ValueError):
        qr_covariance(a)


def test_rank_deficient_graph_cannot_be_rescued(monkeypatch):
    # One relative pose factor leaves the global pose gauge unconstrained.
    graph, values = gtsam.NonlinearFactorGraph(), gtsam.Values()
    keys = [gtsam.symbol("x", i) for i in range(2)]
    for key in keys:
        values.insert(key, gtsam.Pose3())
    graph.add(
        gtsam.BetweenFactorPose3(*keys, gtsam.Pose3(), gtsam.noiseModel.Isotropic.Sigma(6, 1.0))
    )

    def broken(*args):
        raise RuntimeError("Indeterminate linear system")

    monkeypatch.setattr(gtsam, "Marginals", broken)
    with pytest.raises(ValueError):
        pose_covariances(graph, values, keys)


def test_ordered_pose_blocks_match_gtsam_with_clock_and_velocity(monkeypatch):
    # Mixed variable dimensions detect block/order errors (Pose3 tangent rot,trans).
    graph, values = gtsam.NonlinearFactorGraph(), gtsam.Values()
    x, v, c = gtsam.symbol("x", 0), gtsam.symbol("v", 0), gtsam.symbol("c", 0)
    pose = gtsam.Pose3(gtsam.Rot3.Ypr(0.4, -0.2, 0.1), np.array([3.0, 4.0, 5.0]))
    values.insert(x, pose)
    values.insert(v, np.zeros(3))
    values.insert(c, 2.0)
    sigmas = np.array([0.1, 0.2, 0.3, 1.0, 2.0, 3.0])
    graph.add(gtsam.PriorFactorPose3(x, pose, gtsam.noiseModel.Diagonal.Sigmas(sigmas)))
    graph.add(gtsam.PriorFactorVector(v, np.zeros(3), gtsam.noiseModel.Isotropic.Sigma(3, 2.0)))
    graph.add(gtsam.PriorFactorDouble(c, 2.0, gtsam.noiseModel.Isotropic.Sigma(1, 4.0)))
    expected = gtsam.Marginals(graph, values).marginalCovariance(x)

    def broken(*args):
        raise RuntimeError("Indeterminate linear system")

    monkeypatch.setattr(gtsam, "Marginals", broken)
    blocks, _ = pose_covariances(graph, values, [x])
    np.testing.assert_allclose(blocks[0], expected, rtol=1e-12, atol=1e-14)


def test_large_state_refused_before_dense_allocation(monkeypatch):
    values = gtsam.Values()
    values.insert(gtsam.symbol("v", 0), np.zeros(257))
    graph = gtsam.NonlinearFactorGraph()

    def broken(*args):
        raise RuntimeError("Indeterminate linear system")

    monkeypatch.setattr(gtsam, "Marginals", broken)
    with pytest.raises(ValueError, match="limited to short graphs"):
        pose_covariances(graph, values, [])

"""Exercise the OpenFOAM metric writer without a mesh or a solver run."""
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from openfoam import compute_l2_error as scorer


# For radii 1 and 2 m and angular speeds 1 and 0 rad/s, evaluate
# p/rho = (r**2 - 16*log(r) - 16/r**2)/18 at r = 5/4 and 7/4 m.
Q0, Q1 = -0.6804331567237420, -0.6175468001602850


class OpenFOAMMetrics(unittest.TestCase):
    def score(self, dp=0.0, dx=0.0, dy=0.0):
        # Two samples on different axes. Ring areas are proportional to 5:7.
        centres = np.array([[1.25, 0.0], [0.0, 1.75]])
        areas = np.array([5.0, 7.0]) * math.pi / 4
        with tempfile.TemporaryDirectory() as folder:
            case = Path(folder)
            (case / "parameters.json").write_text(json.dumps({
                "inner_radius[m]": 1.0,
                "outer_radius[m]": 2.0,
                "angular_velocity_inner_cylinder[rad/s]": 1.0,
            }))
            time = case / "1"
            time.mkdir()
            (time / "p").write_text(
                "internalField nonuniform List<scalar> 2\n(\n"
                f"{Q0 + 8}\n{Q1 + 8 + dp}\n);\n"
            )
            (time / "U").write_text(
                "internalField nonuniform List<vector> 2\n(\n"
                f"({dx} {13 / 20 + dy} 0)\n({-5 / 28} 0 0)\n);\n"
            )
            with patch.object(scorer, "compute_cell_centres_and_areas",
                              return_value=(centres, areas)):
                scorer.process_config(case)
            return json.loads((case / "solution_metrics.json").read_text())

    def test_constant_pressure_shift(self):
        result = self.score()
        self.assertAlmostEqual(result["l2_error_pressure_rel"], 0, delta=1e-12)
        self.assertAlmostEqual(result["l2_error_velocity_rel"], 0, delta=1e-12)

    def test_pressure_error_away_from_reference_cell(self):
        result = self.score(dp=0.25)
        expected = 0.25 * math.sqrt(7 / (5 * Q0**2 + 7 * Q1**2))
        self.assertAlmostEqual(result["l2_error_pressure_rel"], expected, delta=1e-12)
        self.assertAlmostEqual(result["l2_error_velocity_rel"], 0, delta=1e-12)

    def test_both_velocity_components(self):
        result = self.score(dx=0.03, dy=-0.04)
        expected = 0.05 * math.sqrt(5 / (5 * (13 / 20)**2 + 7 * (5 / 28)**2))
        self.assertAlmostEqual(result["l2_error_velocity_rel"], expected, delta=1e-12)
        self.assertAlmostEqual(result["l2_error_pressure_rel"], 0, delta=1e-12)

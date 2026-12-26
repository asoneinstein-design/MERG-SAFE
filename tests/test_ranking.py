from marg_safe.schema import Obstruction
from marg_safe.ranking import compute_timeline


def test_pair_removal_restores_required_path():
    walk = [[0,0],[12,0],[12,2.2],[0,2.2]]
    obs = [
        Obstruction("O1", "lower blocker", [[5,0],[6,0],[6,1.0],[5,1.0]], 0, 10, "parking"),
        Obstruction("O2", "upper blocker", [[5,1.0],[6,1.0],[6,2.2],[5,2.2]], 0, 10, "vending"),
    ]
    timeline, ranking = compute_timeline(walk, obs, [1.5,1.1], [10.5,1.1], 10, 1.8, 0.1, 5, True)
    pair = ranking[ranking.fix_id == "O1+O2"].iloc[0]
    singles = ranking[ranking.fix_type == "single_obstruction"]
    assert pair.compliant_path_minutes_restored > 0
    assert (singles.compliant_path_minutes_restored == 0).all()

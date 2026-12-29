"""Tests for unified Plotly chart templates."""
from ui import charts


def test_plotly_charts_use_transparent_ops_template():
    curve = [{"timeSec": 0, "evacuated": 0, "remaining": 10}, {"timeSec": 5, "evacuated": 10, "remaining": 0}]
    f_curve = charts.evacuation_curve_chart(curve, 10)
    f_exit = charts.exit_utilization_chart({"Exit A": 6, "Exit B": 4})
    f_donut = charts.rollcall_donut_chart({"safe": 5, "missing": 1, "needs-help": 1, "unknown": 1, "unmarked": 2})
    for fig in (f_curve, f_exit, f_donut):
        assert fig.layout.paper_bgcolor == "rgba(0,0,0,0)"

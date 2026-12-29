"""Tests for offline Three.js assets and rerun state signature bridge."""
from ui.sim3d_component import _load_vendor_js, _state_signature


def test_vendor_assets_are_bundled_locally():
    assert len(_load_vendor_js("three.min.js")) > 100000
    assert len(_load_vendor_js("OrbitControls.js")) > 10000


def test_state_signature_changes_on_blocked_exit():
    a = {"building": {"id": "b1", "floors": [{}]}, "blockedExitId": "", "scenario": "normal", "people": [{}]}
    b = {"building": {"id": "b1", "floors": [{}]}, "blockedExitId": "ex-1", "scenario": "blocked", "people": [{}]}
    assert _state_signature(a) != _state_signature(b)

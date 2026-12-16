from types import SimpleNamespace

from app.providers.google_monitoring import _numeric_value


class Value:
    def __init__(self, double=None, integer=None):
        self.double_value = double
        self.int64_value = integer

    def HasField(self, name):
        return (name == "double_value" and self.double_value is not None) or (name == "int64_value" and self.int64_value is not None)


def test_monitoring_value_conversion_supports_numeric_oneof():
    assert _numeric_value(SimpleNamespace(value=Value(double=0.72))) == 0.72
    assert _numeric_value(SimpleNamespace(value=Value(integer=42))) == 42.0
    assert _numeric_value(SimpleNamespace(value=Value())) is None

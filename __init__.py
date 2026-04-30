"""Splat View Coverage plugin entrypoint."""

_classes = []


def on_load():
    """Register plugin classes when LichtFeld loads the plugin."""
    import lichtfeld as lf

    from .panels.coverage_panel import CoveragePanel

    global _classes
    _classes = [CoveragePanel]
    for cls in _classes:
        lf.register_class(cls)
    lf.log.info("Splat View Coverage plugin loaded")


def on_unload():
    """Unregister plugin classes when LichtFeld unloads the plugin."""
    import lichtfeld as lf

    for cls in reversed(_classes):
        lf.unregister_class(cls)
    lf.log.info("Splat View Coverage plugin unloaded")

STATUS_FILTERS = {
    "Activas": frozenset({"active", "waiting", "paused"}),
    "Descargando": frozenset({"active"}),
    "En espera": frozenset({"waiting"}),
    "Pausadas": frozenset({"paused"}),
    "Completadas": frozenset({"complete"}),
    "Con error": frozenset({"error"}),
}


def matches_status_filter(filter_name, status):
    return status in STATUS_FILTERS.get(filter_name, ())

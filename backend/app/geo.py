from sqlalchemy import literal_column


def distance_m(table: str, lat: float, lon: float):
    """PostGIS: берілген нүктеге дейінгі қашықтық (метр). lat/lon — тек float."""
    lat, lon = float(lat), float(lon)
    return literal_column(
        f"ST_Distance(ST_SetSRID(ST_MakePoint({table}.lon, {table}.lat), 4326)::geography, "
        f"ST_SetSRID(ST_MakePoint({lon!r}, {lat!r}), 4326)::geography)"
    )

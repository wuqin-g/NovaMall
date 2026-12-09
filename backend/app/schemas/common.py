from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer


def _to_utc_z(dt:datetime)->str:
    if dt.tzinfo is None:
        dt=dt.replace(tzinfo=timezone.utc)
    else:
        dt=dt.astimezone(timezone.utc)
    return dt.isoformat().replace("+00:00","Z")

UtcDateTime=Annotated[datetime,PlainSerializer(_to_utc_z,return_type=str)]










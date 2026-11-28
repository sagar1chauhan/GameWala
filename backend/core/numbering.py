from django.db import transaction

from .models import Sequence


def next_seq(name: str) -> int:
    with transaction.atomic():
        seq, _ = Sequence.objects.select_for_update().get_or_create(name=name)
        seq.value += 1
        seq.save(update_fields=["value"])
        return seq.value


def next_code(prefix: str, width: int = 6) -> str:
    """RJ-000001 style ids for repairs, returns etc."""
    return f"{prefix}-{next_seq(prefix):0{width}d}"

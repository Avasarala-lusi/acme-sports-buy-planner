"""Rolling capacity ledger built from our own assignments (client decision).

Units are recorded per factory per production week. The static fact_factory_utilization
table is not used for planning decisions.
"""
from collections import defaultdict
from copy import deepcopy
from datetime import date, timedelta
from functools import lru_cache
import pandas as pd

from engine.calendar import manufacturing_weights


def _weekly_units():
    return defaultdict(float)


@lru_cache(maxsize=4096)
def _open_weekdays(closures, factory, week):
    relevant = [(a, b) for f, a, b in closures if f == factory]
    return sum(not any(a <= day <= b for a, b in relevant)
               for day in (week + timedelta(days=n) for n in range(5)))


class CapacityLedger:
    def __init__(self, weekly_capacity: dict[str, int], spread: bool = True, closures=None):
        self.capacity = dict(weekly_capacity)
        self.spread = spread
        self.units: dict[str, dict[date, float]] = defaultdict(_weekly_units)
        # disruption drill: (factory, first day, last day) periods with no capacity
        self.closures = tuple((f, pd.Timestamp(a).date(), pd.Timestamp(b).date()) for f, a, b in closures or [])

    def closed(self, factory: str, week) -> bool:
        return bool(self.closures and _open_weekdays(self.closures, factory, pd.Timestamp(week).date()) == 0)

    def weekly_limit(self, factory: str, week) -> float:
        """Partial closures remove a proportional share of weekly capacity."""
        if not self.closures:
            return self.capacity[factory]
        return self.capacity[factory] * _open_weekdays(self.closures, factory, pd.Timestamp(week).date()) / 5

    def copy(self) -> "CapacityLedger":
        new = CapacityLedger(self.capacity, self.spread)
        new.closures = self.closures
        new.units = deepcopy(self.units)
        return new

    def weeks_for(self, start, mfg_days: int) -> list[date]:
        weeks = [w for w, _ in manufacturing_weights(pd.Timestamp(start), float(mfg_days))]
        return weeks if self.spread else weeks[:1]

    def utilization(self, factory: str, weeks: list[date]) -> float:
        """Highest utilisation (%) across the given weeks."""
        return max((self._load_pct(factory, w, self.units[factory].get(w, 0.0))
                    for w in weeks), default=0.0)

    def _load_pct(self, factory, week, units):
        cap = self.weekly_limit(factory, week)
        return units / cap * 100 if cap else (float("inf") if units > 1e-9 else 0.0)

    def allocations(self, start, mfg_days, qty):
        weights = manufacturing_weights(pd.Timestamp(start), float(mfg_days))
        if not self.spread:
            return [(weights[0][0], qty)]
        allocated = [(w, qty * weight) for w, weight in weights]
        # Preserve all units despite floating-point arithmetic; removal uses identical weights.
        w, _ = allocated[-1]
        allocated[-1] = (w, qty - sum(n for _, n in allocated[:-1]))
        return allocated

    def utilization_with(self, factory: str, start, mfg_days: int, qty: float) -> float:
        """Highest utilisation (%) over the lot's production weeks if the lot were added."""
        return max(self._load_pct(factory, w, self.units[factory].get(w, 0.0) + n)
                   for w, n in self.allocations(start, mfg_days, qty))

    def add(self, factory: str, start, mfg_days: int, qty: float) -> None:
        for w, n in self.allocations(start, mfg_days, qty):
            self.units[factory][w] += n

    def remove(self, factory: str, start, mfg_days: int, qty: float) -> None:
        self.add(factory, start, mfg_days, -qty)

    def table(self):
        import pandas as pd
        rows = [
            {"factory_id": f, "week": w, "units": u,
             "weekly_capacity": self.weekly_limit(f, w), "utilization_pct": self._load_pct(f, w, u)}
            for f, weeks in self.units.items() for w, u in weeks.items() if abs(u) > 1e-9
        ]
        cols = ["factory_id", "week", "units", "weekly_capacity", "utilization_pct"]
        return pd.DataFrame(rows, columns=cols).sort_values(["factory_id", "week"]).reset_index(drop=True)

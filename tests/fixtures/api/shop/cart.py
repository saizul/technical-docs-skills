"""Shopping cart model."""

from __future__ import annotations


class Cart:
    """A shopping cart.

    Attributes:
        owner (str): Who owns the cart.
    """

    def __init__(self, owner: str, *, currency: str = "EUR") -> None:
        self.owner = owner
        self.currency = currency
        self._items: dict[str, int] = {}

    def add(self, sku: str, qty: int = 1) -> None:
        """Add an item.

        Args:
            sku (str): Stock keeping unit.
            qty: Quantity to add. Must be
                positive.

        Raises:
            ValueError: If qty is not positive.
        """
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._items[sku] = self._items.get(sku, 0) + qty

    @property
    def count(self) -> int:
        """Number of items in the cart."""
        return sum(self._items.values())

    def clear(self):
        self._items.clear()

    def _secret(self):
        """Not public."""


def total(prices: list[float], discount: float = 0.0) -> float:
    """Sum prices and apply a discount.

    Parameters
    ----------
    prices : list of float
        Item prices.
    discount : float
        Fraction between 0 and 1.

    Returns
    -------
    float
        The discounted total.

    Examples
    --------
    >>> total([10.0, 5.0], 0.1)
    13.5
    """
    return sum(prices) * (1 - discount)


async def fetch(url: str, /, retries: int = 3, *args, timeout: float | None = None, **kw) -> bytes:
    return b""


def _helper():
    pass

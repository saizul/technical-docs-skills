# Docstring styles

Use one style per project. The generator renders these sections: Args / Arguments /
Parameters, Keyword Args, Returns, Yields, Raises, Attributes, Examples, Note(s).

## Google style

```python
def fetch(url: str, retries: int = 3) -> bytes:
    """Download a URL and return the body.

    Retries on connection errors with exponential backoff.

    Args:
        url: Absolute http(s) URL.
        retries (int): Attempts before giving up. Must be >= 1.

    Returns:
        The response body.

    Raises:
        ValueError: If ``url`` is not absolute.
        TimeoutError: If every attempt timed out.

    Examples:
        >>> fetch("https://example.com")[:15]
        b'<!doctype html>'
    """
```

## NumPy style

```python
def total(prices, discount=0.0):
    """Sum prices and apply a discount.

    Parameters
    ----------
    prices : list of float
        Item prices.
    discount : float, optional
        Fraction between 0 and 1.

    Returns
    -------
    float
        The discounted total.
    """
```

## What a good docstring says

- First line: what it does, in the imperative or third person, ending with a period.
- Every parameter: meaning, unit, allowed range, default behaviour, `None` meaning.
- Return value: shape and type; what "empty" means.
- Errors: which exceptions, and when.
- Side effects: network, files, global state, mutation of arguments.
- Thread safety or async notes when relevant.
- An example for anything non-obvious; examples can be tested with `python -m doctest`.

## OpenAPI descriptions

| Field | Write |
| --- | --- |
| `summary` | 2-6 words, verb first: "Create an order" |
| `description` | behaviour, side effects, idempotency, permissions needed |
| parameter `description` | meaning, format, allowed values, default |
| schema property `description` | meaning and unit; mark `required` correctly |
| responses | every status the endpoint really returns, including 400/401/403/404/409/422/429 |
| `operationId` | stable camelCase id; SDK generators use it as the method name |
| `examples` | one realistic request and response body |

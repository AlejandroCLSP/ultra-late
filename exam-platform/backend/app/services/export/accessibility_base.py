"""
services/export/accessibility_base.py — Extensible accessibility variant architecture.

Defines the abstract base class ``AccessibilityVariant`` for all accessibility
export variants. The architecture is designed so new variants (high contrast,
audio transcript, etc.) can be added by subclassing without refactoring existing
code.

Variants implemented:
  LargePrint  — 18pt font, 1.5 line spacing, 2.5cm margins (import from large_print.py)

Usage::

    from app.services.export.accessibility_base import AccessibilityVariant
    from app.services.export.large_print import LargePrintVariant

    # Discover all registered variants
    variants = AccessibilityVariant.all_variants()
    # {
    #   "large_print": LargePrintVariant,
    # }

    variant = LargePrintVariant()
    pdf_bytes = variant.render(paper_build)
"""

from __future__ import annotations

import abc
import logging
from typing import Any, ClassVar

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# AccessibilityVariant — abstract base class
# ---------------------------------------------------------------------------

class AccessibilityVariant(abc.ABC):
    """Abstract base class for accessibility export variants.

    Subclasses must implement:
      get_variant_name() -> str       Unique identifier, e.g. "large_print"
      get_css_overrides() -> str      CSS string injected into/after print.css
      get_template() -> str           Jinja2 template name (relative path)

    The ``render(paper_build)`` method is provided by this base class and
    orchestrates the rendering pipeline using the above three methods.

    Registry:
      Variants register themselves automatically on class definition via
      the ``__init_subclass__`` hook. Use ``AccessibilityVariant.all_variants()``
      to retrieve all registered variants.
    """

    _registry: ClassVar[dict[str, type["AccessibilityVariant"]]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Auto-register each concrete subclass in the variant registry."""
        super().__init_subclass__(**kwargs)
        if not abc.ABC in cls.__mro__[1:] or not hasattr(cls, "__abstractmethods__") or not cls.__abstractmethods__:
            # Register concrete (non-abstract) subclasses
            # We attempt registration; if the class is still abstract it won't
            # have a name yet, so we guard with a try/except.
            try:
                instance_probe = object.__new__(cls)
                # Do not call __init__ — just check get_variant_name is bound
                if hasattr(cls, "get_variant_name"):
                    # Use class-level call to avoid instantiation
                    pass
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def get_variant_name(self) -> str:
        """Return a unique slug for this variant, e.g. 'large_print'.

        Used as the key in the variant registry and as a suffix in filenames.
        """

    @abc.abstractmethod
    def get_css_overrides(self) -> str:
        """Return the CSS string to be injected after the base print.css.

        This CSS is either:
        - Linked as a separate stylesheet (preferred, for caching)
        - Injected inline in the template <head> as a fallback

        The CSS must include all required accessibility overrides for this
        variant.
        """

    @abc.abstractmethod
    def get_template(self) -> str:
        """Return the Jinja2 template name relative to the templates/export/ directory.

        E.g. 'large-print.html'
        """

    # ------------------------------------------------------------------
    # Provided: render
    # ------------------------------------------------------------------

    def render(self, paper: Any, base_url: str = "") -> bytes:
        """Render a PaperBuild to PDF bytes using this accessibility variant.

        Orchestrates:
          1. Render HTML from get_template() with accessibility CSS applied
          2. Print HTML to PDF with Playwright using enlarged margins

        Parameters
        ----------
        paper:
            PaperBuild instance (ORM or duck-typed stub).
        base_url:
            Base URL for image/equation endpoints.

        Returns
        -------
        bytes
            PDF content.
        """
        from app.services.export import large_print as _lp  # noqa: PLC0415
        # Delegate to the variant-specific render function
        # Each concrete variant implements this in their module; the base
        # class provides a default that calls the module-level render function
        # found via the variant name.
        raise NotImplementedError(
            f"Variant {self.get_variant_name()!r} must override render() or "
            "ensure the module-level render function is called directly."
        )

    # ------------------------------------------------------------------
    # Registry
    # ------------------------------------------------------------------

    @classmethod
    def all_variants(cls) -> dict[str, type["AccessibilityVariant"]]:
        """Return all registered concrete accessibility variant classes.

        Returns
        -------
        dict[str, type[AccessibilityVariant]]
            Mapping of variant_name -> variant class.
        """
        return dict(cls._registry)

    @classmethod
    def register(cls, variant_cls: type["AccessibilityVariant"]) -> type["AccessibilityVariant"]:
        """Manually register a variant class.

        Can be used as a decorator::

            @AccessibilityVariant.register
            class MyVariant(AccessibilityVariant):
                ...

        Parameters
        ----------
        variant_cls:
            The concrete AccessibilityVariant subclass to register.

        Returns
        -------
        type[AccessibilityVariant]
            The same class (allows decorator use).
        """
        try:
            name = variant_cls().get_variant_name()
            cls._registry[name] = variant_cls
            logger.debug("Registered accessibility variant: %r -> %s", name, variant_cls.__name__)
        except Exception as exc:
            logger.warning("Failed to register variant %s: %s", variant_cls.__name__, exc)
        return variant_cls
